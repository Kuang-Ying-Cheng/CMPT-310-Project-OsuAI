from Utils.common_package_importer import *

import math
from collections import deque
import numpy as np

from Objects.Osu.PredictedGameplay.PredictedElement import *
from Objects.Osu.PredictedGameplay.PredictedFrame import *
from Objects.Osu.PredictedGameplay.TrackedElement import *

__all__ = [ 'OSURL_OBS_SCALE', 'C_GameplayTracker' ]

OSURL_OBS_SCALE = np.array(
	[
		512.0, 384.0, math.hypot( 512.0, 384.0 ), 1000.0, 1.0,
		1.0, 1.0, 1.0, 1000.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 640.0, 512.0, 384.0, 1.0,
	],
	dtype = np.float32,
)


class C_GameplayTracker:

	def __init__(
		self,
		playfield_rect: tuple[ float, float, float, float ] | None = None,
		max_missed_frames: int = 2,
		initial_preempt_ms: float = 750.0,
	):
		self.playfield_rect    = playfield_rect
		self.max_missed_frames = max_missed_frames
		self._init_preempt_ms  = initial_preempt_ms
		self.reset()

	def reset( self, playfield_rect: tuple[ float, float, float, float ] | None = None ):
		if playfield_rect is not None:
			self.playfield_rect = playfield_rect

		self.current_time     = 0.0
		self.frame_index      = 0
		self.cursor_logic     = (256.0, 192.0)
		self.button_held      = False
		self.shrink_rate      = 3.0 / self._init_preempt_ms
		self.circle_radius_px = 40.0
		self._next_track_id   = 1
		self._radius_samples  = deque( maxlen = 64 )
		self._shrink_rates    = deque( maxlen = 32 )

		self.circles: list[ C_TrackedCircle ] = [ ]
		self.sliders: list[ C_TrackedSlider ] = [ ]
		self.spinner: C_TrackedSpinner | None = None
		self.focus: C_TrackedElement | None   = None

	@property
	def estimated_preempt_ms( self ) -> float: return 3.0 / self.shrink_rate

	@property
	def scale_to_screen( self ) -> float: return self.playfield_rect[ 2 ] / 512.0 if self.playfield_rect is not None else 1.0

	@property
	def circle_radius_logic( self ) -> float: return self.circle_radius_px / self.scale_to_screen

	def to_logic( self, screen_pos: tuple[ float, float ] ) -> tuple[ float, float ]:
		px, py, pw, _ = self.playfield_rect
		s             = pw / 512.0
		return (screen_pos[ 0 ] - px) / s, (screen_pos[ 1 ] - py) / s

	def to_screen( self, logic_pos: tuple[ float, float ] ) -> tuple[ float, float ]:
		px, py, pw, _ = self.playfield_rect
		s             = pw / 512.0
		return px + logic_pos[ 0 ] * s, py + logic_pos[ 1 ] * s

	def update(
		self,
		pred: C_PredictedFrame,
		dt_ms: float,
		button_held: bool = False,
		cursor_logic: tuple[ float, float ] | None = None,
	) -> C_TrackedElement | None:
		if self.playfield_rect is None:
			self.playfield_rect = self._default_playfield_rect( pred.image_width, pred.image_height )

		prev_cursor       = self.cursor_logic
		prev_held         = self.button_held
		self.current_time += dt_ms
		self.frame_index  += 1
		self.button_held  = button_held

		if cursor_logic is not None:
			self.cursor_logic = cursor_logic
		elif pred.cursor is not None:
			self.cursor_logic = self.to_logic( pred.cursor.screen_center_position )

		# 更新圆圈屏幕半径估计（等效 CS）
		for c in pred.circles:
			self._radius_samples.append( c.radius )
		if self._radius_samples:
			self.circle_radius_px = float( np.median( self._radius_samples ) )

		# 1. 若上一帧触发新鲜按下，优先消费当前最早到点的焦点（防叠音互吞与重按失败）
		if self.button_held and not prev_held:
			self._consume_click()

		# 2. 以收缩圈为主导，在三维 (x, y, expected_scale) 空间建轨与更新
		self._update_from_approach_circles( pred )

		# 3. 用 pred_circle 精修最上层可见圆圈圆心，并在无缩圈时兜底建轨
		self._refine_with_circles( pred.circles )

		# 4. 更新滑条（新滑条只认领同位最晚/最大半径轨迹）、关联折返箭头与滑条球
		self._update_sliders( pred, dt_ms )

		# 5. 更新转盘
		self._update_spinner( pred, prev_cursor, prev_held )

		# 6. 清理过期轨迹（临近到点已锁定的圆圈按 start_time 倒计时保活）
		self._prune_expired()

		# 7. 选择焦点
		self.focus = self._select_focus()
		return self.focus

	def to_osurl_obs( self, normalized: bool = True ) -> np.ndarray:
		obj = self.focus
		if obj is None:
			return np.zeros( 19, dtype = np.float32 )

		tx, ty = obj.current_target_pos
		cx, cy = self.cursor_logic
		dx     = tx - cx
		dy     = ty - cy
		dist   = math.hypot( dx, dy )
		t_rem  = obj.start_time - self.current_time

		duration = obj.estimated_duration
		if isinstance( obj, C_TrackedSlider ):
			progress      = obj.ball_progress if obj.head_hit else 0.0
			head_hit      = float( obj.head_hit )
			tracked_ratio = min( 1.0, obj.tracked_ms / duration ) if duration > 0 else 0.0
			rot_turns     = 0.0
		elif isinstance( obj, C_TrackedSpinner ):
			progress      = float( np.clip( (self.current_time - obj.start_time) / duration, 0.0, 1.0 ) ) if obj.is_expanded else 0.0
			head_hit      = 0.0
			tracked_ratio = 0.0
			rot_turns     = obj.rotation / (2.0 * math.pi)
		else:
			progress      = 0.0
			head_hit      = 0.0
			tracked_ratio = 0.0
			rot_turns     = 0.0

		angle       = math.atan2( cy - obj.y, cx - obj.x )
		radial_dist = math.hypot( cx - obj.x, cy - obj.y )
		ex, ey      = obj.endpoint_pos

		obs = np.array(
			[
				dx, dy, dist, t_rem, float( self.button_held ),
				float( obj.kind == E_TrackedKind.circle ),
				float( obj.kind == E_TrackedKind.slider ),
				float( obj.kind == E_TrackedKind.spinner ),
				duration, progress, head_hit, tracked_ratio, rot_turns,
				math.sin( angle ), math.cos( angle ), radial_dist,
				ex - obj.x, ey - obj.y, float( obj.spans ),
			],
			dtype = np.float32,
		)
		return obs / OSURL_OBS_SCALE if normalized else obs

	# region Internal Tracking Logic

	def _new_id( self ) -> int:
		tid                  = self._next_track_id
		self._next_track_id += 1
		return tid

	def _unhit_tracks( self ) -> list[ C_TrackedElement ]:
		return [ *self.circles, *(s for s in self.sliders if not s.head_hit) ]

	def _consume_click( self ):
		unhit = self._unhit_tracks()
		if not unhit: return

		hit_r    = self.circle_radius_logic * 1.2
		eligible = [
			o for o in unhit
			if math.hypot( self.cursor_logic[ 0 ] - o.x, self.cursor_logic[ 1 ] - o.y ) <= hit_r
			and o.start_time - self.current_time <= 180.0
		]
		if not eligible: return

		earliest = min( eligible, key = lambda o: o.start_time )
		if isinstance( earliest, C_TrackedCircle ):
			self.circles.remove( earliest )
		elif isinstance( earliest, C_TrackedSlider ):
			earliest.mark_head_hit( self.current_time )

	def _reconstruct_approach_circle(
		self,
		ac: C_PredApproachCircle,
		pred_circles: list[ C_PredCircle ],
		width: float,
		height: float,
	) -> tuple[ tuple[ float, float ], float ]:
		x1, y1, x2, y2 = ac.screen_box
		margin         = 3.0
		clip_l         = x1 <= margin
		clip_r         = x2 >= width - margin
		clip_t         = y1 <= margin
		clip_b         = y2 >= height - margin

		# 单轴或未裁切：直接精确反推圆心与半径
		if not clip_l and not clip_r:
			r  = (x2 - x1) * 0.5
			cx = (x1 + x2) * 0.5
			if clip_t and not clip_b:   cy = y2 - r
			elif clip_b and not clip_t: cy = y1 + r
			else:
				cy = (y1 + y2) * 0.5
				r  = max( x2 - x1, y2 - y1 ) * 0.5
			return self.to_logic( (cx, cy) ), max( 1.0, r / self.circle_radius_px )

		if not clip_t and not clip_b:
			r  = (y2 - y1) * 0.5
			cy = (y1 + y2) * 0.5
			cx = (x2 - r) if clip_l else (x1 + r)
			return self.to_logic( (cx, cy) ), max( 1.0, r / self.circle_radius_px )

		# 角落双边裁切：优先借内部同心 pred_circle 的圆心与未裁切边求精确半径
		best_c: C_PredCircle | None = None
		best_err                    = self.circle_radius_px * 0.5
		best_r                      = ac.radius

		for c in pred_circles:
			px, py = c.screen_center_position
			if not (x1 <= px <= x2 and y1 <= py <= y2): continue
			dists = [ ]
			if not clip_l: dists.append( px - x1 )
			if not clip_r: dists.append( x2 - px )
			if not clip_t: dists.append( py - y1 )
			if not clip_b: dists.append( y2 - py )
			if not dists: continue
			est_r = float( np.mean( dists ) )
			err   = max( abs( d - est_r ) for d in dists ) if len( dists ) >= 2 else 0.0
			if err <= best_err:
				best_err = err
				best_c   = c
				best_r   = est_r

		if best_c is not None:
			return self.to_logic( best_c.screen_center_position ), max( 1.0, best_r / self.circle_radius_px )

		r  = ac.radius
		cx = (x2 - r) if clip_l else (x1 + r)
		cy = (y2 - r) if clip_t else (y1 + r)
		return self.to_logic( (cx, cy) ), max( 1.0, r / self.circle_radius_px )

	def _update_from_approach_circles( self, pred: C_PredictedFrame ):
		if not pred.approach_circles: return

		w, h       = float( pred.image_width ), float( pred.image_height )
		parsed     = [ self._reconstruct_approach_circle( ac, pred.circles, w, h ) for ac in pred.approach_circles ]
		candidates = self._unhit_tracks()
		pos_thresh = self.circle_radius_logic * 0.85

		# 三维 (x, y, expected_scale) 贪心匹配，天然分离同位叠音
		pairs: list[ tuple[ float, int, int ] ] = [ ]
		for ai, ((lx, ly), scale) in enumerate( parsed ):
			for ci, tr in enumerate( candidates ):
				pos_dist = math.hypot( lx - tr.x, ly - tr.y )
				if pos_dist > pos_thresh: continue
				if tr.approach_scale is not None and scale > tr.approach_scale + 0.25: continue

				exp_scale = tr.predict_approach_scale( self.current_time, self.shrink_rate )
				scale_err = abs( scale - exp_scale )
				if scale_err > 0.55: continue

				cost = (pos_dist / self.circle_radius_logic) + scale_err * 2.5
				pairs.append( (cost, ai, ci) )

		pairs.sort( key = lambda item: item[ 0 ] )
		used_ac: set[ int ]  = set()
		used_tr: set[ int ]  = set()
		rate_updated         = False

		for _, ai, ci in pairs:
			if ai in used_ac or ci in used_tr: continue
			used_ac.add( ai )
			used_tr.add( ci )

			(lx, ly), scale    = parsed[ ai ]
			tr                 = candidates[ ci ]
			tr.x               = tr.x * 0.7 + lx * 0.3
			tr.y               = tr.y * 0.7 + ly * 0.3
			tr.last_seen_frame = self.frame_index
			tr.add_approach_sample( self.current_time, scale, self.shrink_rate )

			fitted = tr.fit_shrink_rate()
			if fitted is not None:
				self._shrink_rates.append( fitted )
				self.shrink_rate = float( np.median( self._shrink_rates ) )
				rate_updated     = True

		# 未匹配的新收缩圈：直接建新轨（即便同坐标已有更早的叠音圈）
		for ai, ((lx, ly), scale) in enumerate( parsed ):
			if ai in used_ac or scale < 1.15: continue
			tr = C_TrackedCircle( self._new_id(), lx, ly, self.current_time, self.frame_index )
			tr.add_approach_sample( self.current_time, scale, self.shrink_rate )
			self.circles.append( tr )

		if rate_updated:
			for tr in self._unhit_tracks():
				tr.recompute_start_time( self.shrink_rate )

	def _refine_with_circles( self, pred_circles: list[ C_PredCircle ] ):
		thresh = self.circle_radius_logic * 0.8

		for p_circle in pred_circles:
			cx, cy = self.to_logic( p_circle.screen_center_position )
			near   = [ o for o in self._unhit_tracks() if math.hypot( cx - o.x, cy - o.y ) <= thresh ]

			if near:
				# 最早到点的物件画在最上层，用高精度 pred_circle 精修其圆心
				top_obj                 = min( near, key = lambda o: o.start_time )
				top_obj.x               = top_obj.x * 0.5 + cx * 0.5
				top_obj.y               = top_obj.y * 0.5 + cy * 0.5
				top_obj.last_seen_frame = self.frame_index
			else:
				# 若当前没有同位活跃滑条，兜底建轨（防极端漏检缩圈）
				if any( math.hypot( cx - s.x, cy - s.y ) <= thresh for s in self.sliders ): continue
				tr            = C_TrackedCircle( self._new_id(), cx, cy, self.current_time, self.frame_index )
				tr.start_time = self.current_time + self.estimated_preempt_ms
				self.circles.append( tr )

	def _update_sliders( self, pred: C_PredictedFrame, dt_ms: float ):
		used_tracks: set[ int ] = set()
		match_thresh            = self.circle_radius_logic * 1.6
		circle_centers          = [ self.to_logic( c.screen_center_position ) for c in pred.circles ]
		ball_centers            = [ self.to_logic( b.screen_center_position ) for b in pred.slider_balls ]

		for p_slider in pred.sliders:
			if len( p_slider.keypoints ) < 2: continue
			path_logic = [ self.to_logic( pt ) for pt in p_slider.keypoints ]
			h_new      = path_logic[ 0 ]
			t_new      = path_logic[ -1 ]
			new_len    = C_TrackedSlider.polyline_length( path_logic )

			has_head_circle = any(
				min( math.hypot( h_new[ 0 ] - cx, h_new[ 1 ] - cy ), math.hypot( t_new[ 0 ] - cx, t_new[ 1 ] - cy ) ) <= self.circle_radius_logic * 0.85
				for cx, cy in circle_centers
			)
			has_ball_near = any(
				min( math.hypot( bx - pt[ 0 ], by - pt[ 1 ] ) for pt in path_logic ) <= self.circle_radius_logic * 1.6
				for bx, by in ball_centers
			)

			best_track: C_TrackedSlider | None = None
			best_dist                          = match_thresh
			for tr in self.sliders:
				if tr.track_id in used_tracks: continue
				if tr.head_hit:
					# 蛇形缩回中的旧滑条不会突然变长，且丢球后带未击打圆圈的滑条必为新滑条
					if new_len > tr.visible_length * 1.5 + 30.0: continue
					if tr.ball_seen_frame >= 0 and not has_ball_near and has_head_circle: continue

				d = min(
					math.hypot( h_new[ 0 ] - tr.x, h_new[ 1 ] - tr.y ),
					math.hypot( t_new[ 0 ] - tr.endpoint_pos[ 0 ], t_new[ 1 ] - tr.endpoint_pos[ 1 ] ),
					math.hypot( h_new[ 0 ] - tr.endpoint_pos[ 0 ], h_new[ 1 ] - tr.endpoint_pos[ 1 ] ),
					math.hypot( t_new[ 0 ] - tr.x, t_new[ 1 ] - tr.y ),
				)
				if tr.head_hit:
					d = min(
						d,
						math.hypot( h_new[ 0 ] - tr.ball_pos[ 0 ], h_new[ 1 ] - tr.ball_pos[ 1 ] ),
						math.hypot( t_new[ 0 ] - tr.ball_pos[ 0 ], t_new[ 1 ] - tr.ball_pos[ 1 ] ),
					)
				if d <= best_dist:
					best_dist  = d
					best_track = tr

			if best_track is not None:
				used_tracks.add( best_track.track_id )
				if not best_track.head_hit:
					if math.hypot( t_new[ 0 ] - best_track.x, t_new[ 1 ] - best_track.y ) < math.hypot( h_new[ 0 ] - best_track.x, h_new[ 1 ] - best_track.y ):
						path_logic.reverse()
				best_track.last_seen_frame = self.frame_index
				best_track.update_path( path_logic )
			else:
				promoted, is_flipped = self._pop_latest_circle_for_slider( h_new, t_new )
				if is_flipped:
					path_logic.reverse()
				anchor = (promoted.x, promoted.y) if promoted is not None else path_logic[ 0 ]
				tid    = promoted.track_id if promoted is not None else self._new_id()
				tr     = C_TrackedSlider( tid, path_logic, promoted.created_time if promoted else self.current_time, self.frame_index, anchor )
				if promoted is not None:
					tr.start_time         = promoted.start_time
					tr.approach_scale     = promoted.approach_scale
					tr.last_approach_time = promoted.last_approach_time
					tr.approach_samples   = promoted.approach_samples
				else:
					tr.start_time = self.current_time + self.estimated_preempt_ms
				self.sliders.append( tr )
				used_tracks.add( tr.track_id )

		# 关联折返箭头
		rep_thresh = self.circle_radius_logic * 1.2
		for tr in self.sliders:
			tr.has_reverse_arrow = False
			for rep in pred.reverse_arrows:
				rx, ry = self.to_logic( rep.screen_center_position )
				if (
					math.hypot( rx - tr.x, ry - tr.y ) <= rep_thresh
					or math.hypot( rx - tr.endpoint_pos[ 0 ], ry - tr.endpoint_pos[ 1 ] ) <= rep_thresh
				):
					tr.has_reverse_arrow = True
					break

		# 关联滑条球（记录 ball_seen_frame 主导滑行期生命周期）
		ball_thresh = self.circle_radius_logic * 1.6
		for ball in pred.slider_balls:
			b_logic    = self.to_logic( ball.screen_center_position )
			best_track = None
			best_dist  = ball_thresh
			for tr in self.sliders:
				d = min( math.hypot( b_logic[ 0 ] - pt[ 0 ], b_logic[ 1 ] - pt[ 1 ] ) for pt in tr.full_path_logic )
				if tr.head_hit:
					d = min( d, math.hypot( b_logic[ 0 ] - tr.ball_pos[ 0 ], b_logic[ 1 ] - tr.ball_pos[ 1 ] ) )
				if d <= best_dist:
					best_dist  = d
					best_track = tr
			if best_track is not None:
				best_track.last_seen_frame = self.frame_index
				best_track.ball_seen_frame = self.frame_index
				best_track.update_ball( b_logic, self.current_time, dt_ms, self.cursor_logic, self.button_held, self.circle_radius_logic )

	def _pop_latest_circle_for_slider(
		self,
		h_new: tuple[ float, float ],
		t_new: tuple[ float, float ],
	) -> tuple[ C_TrackedCircle | None, bool ]:
		thresh = self.circle_radius_logic * 0.85
		cands: list[ tuple[ int, bool, C_TrackedCircle ] ] = [ ]

		for i, c in enumerate( self.circles ):
			dh = math.hypot( h_new[ 0 ] - c.x, h_new[ 1 ] - c.y )
			dt = math.hypot( t_new[ 0 ] - c.x, t_new[ 1 ] - c.y )
			if min( dh, dt ) <= thresh:
				cands.append( (i, dt < dh, c) )

		if not cands: return None, False

		# 选最晚（start_time 最大）的候选轨迹；若它已临近点击（scale < 1.5），视为前方叠音圆圈不抢占
		idx, is_flipped, best = max( cands, key = lambda item: item[ 2 ].start_time )
		if best.approach_scale is not None and best.approach_scale < 1.5 and (best.start_time - self.current_time) < 150.0:
			return None, False

		return self.circles.pop( idx ), is_flipped

	def _update_spinner( self, pred: C_PredictedFrame, prev_cursor: tuple[ float, float ], prev_held: bool ):
		if pred.spinners:
			sp     = max( pred.spinners, key = lambda s: s.conf )
			sx, sy = self.to_logic( sp.screen_center_position )
			if self.spinner is None:
				self.spinner = C_TrackedSpinner( self._new_id(), sx, sy, self.current_time, self.frame_index, True, self.estimated_preempt_ms )
			else:
				if not self.spinner.is_expanded:
					self.spinner.is_expanded = True
					self.spinner.start_time  = self.current_time
				self.spinner.x               = sx
				self.spinner.y               = sy
				self.spinner.last_seen_frame = self.frame_index
			self.spinner.accumulate_rotation( prev_cursor, self.cursor_logic, prev_held, self.button_held )

		elif pred.spinner_pres:
			sp     = max( pred.spinner_pres, key = lambda s: s.conf )
			sx, sy = self.to_logic( sp.screen_center_position )
			if self.spinner is None:
				self.spinner = C_TrackedSpinner( self._new_id(), sx, sy, self.current_time, self.frame_index, False, self.estimated_preempt_ms )
			else:
				self.spinner.x               = sx
				self.spinner.y               = sy
				self.spinner.last_seen_frame = self.frame_index

	def _prune_expired( self ):
		cutoff = self.frame_index - self.max_missed_frames

		def keep_unhit( tr: C_TrackedElement ) -> bool:
			if self.current_time > tr.start_time + 180.0: return False
			if tr.last_seen_frame >= cutoff: return True
			return tr.approach_scale is not None and tr.approach_scale <= 1.8 and self.current_time <= tr.start_time + 160.0

		def keep_slider( tr: C_TrackedSlider ) -> bool:
			if not tr.head_hit: return keep_unhit( tr )
			if tr.ball_seen_frame >= 0:
				return self.frame_index - tr.ball_seen_frame <= self.max_missed_frames + 1
			return tr.last_seen_frame >= cutoff and self.current_time <= tr.start_time + 220.0

		self.circles = [ c for c in self.circles if keep_unhit( c ) ]
		self.sliders = [ s for s in self.sliders if keep_slider( s ) ]

		if self.spinner is not None and self.spinner.last_seen_frame < cutoff:
			self.spinner = None

	def _select_focus( self ) -> C_TrackedElement | None:
		active_hold: C_TrackedElement | None = next( (s for s in self.sliders if s.head_hit), None )
		if active_hold is None and self.spinner is not None and self.spinner.is_expanded:
			active_hold = self.spinner
		if active_hold is not None:
			return active_hold

		all_objs: list[ C_TrackedElement ] = self._unhit_tracks()
		if self.spinner is not None:
			all_objs.append( self.spinner )
		if not all_objs: return None
		return min( all_objs, key = lambda o: o.start_time )

	@staticmethod
	def _default_playfield_rect( width: int, height: int ) -> tuple[ float, float, float, float ]:
		scale = min( width / 512.0, height / 384.0 ) * 0.8
		pw    = 512.0 * scale
		ph    = 384.0 * scale
		px    = (width - pw) * 0.5
		py    = (height - ph) * 0.5 + height * 0.016
		return px, py, pw, ph

	# endregion Internal Tracking Logic

	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment