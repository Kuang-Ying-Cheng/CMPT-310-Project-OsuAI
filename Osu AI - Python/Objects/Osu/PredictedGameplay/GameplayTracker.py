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

		# 1. 同时匹配滑条头/尾，自动修正关键点翻转并锚定高精度圆心
		slider_head_circle_ids, slider_head_map = self._match_slider_head_circles( pred.circles, pred.sliders )

		# 2. 更新/新建滑条（含按下上升沿提前确认 head_hit + 滑条球续命）
		self._update_sliders( pred, dt_ms, prev_held, slider_head_map )

		# 3. 更新/新建独立圆圈
		standalone_circles = [ c for i, c in enumerate( pred.circles ) if i not in slider_head_circle_ids ]
		self._update_circles( standalone_circles )

		# 4. 更新/新建转盘
		self._update_spinner( pred, prev_cursor, prev_held )

		# 5. 匹配收缩圈（边缘裁切友好）并在线更新 shrink_rate / start_time
		self._update_approach_circles( pred )

		# 6. 清理超期未见目标
		self._prune_expired()

		# 7. 选择当前焦点目标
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

	def _match_slider_head_circles(
		self,
		pred_circles: list[ C_PredCircle ],
		pred_sliders: list[ C_PredSlider ],
	) -> tuple[ set[ int ], dict[ int, tuple[ int, bool ] ] ]:
		matched_circles: set[ int ]               = set()
		slider_map: dict[ int, tuple[ int, bool ] ] = { }
		thresh                                    = self.circle_radius_px * 0.85

		for si, slider in enumerate( pred_sliders ):
			if len( slider.keypoints ) < 2: continue
			hx, hy    = slider.head_pos
			tx, ty    = slider.tail_pos
			best_idx  = -1
			best_flip = False
			best_dist = thresh

			for ci, circle in enumerate( pred_circles ):
				if ci in matched_circles: continue
				dh = math.hypot( circle.screen_center_x - hx, circle.screen_center_y - hy )
				dt = math.hypot( circle.screen_center_x - tx, circle.screen_center_y - ty )
				if dh <= best_dist:
					best_dist = dh
					best_idx  = ci
					best_flip = False
				if dt < best_dist:
					best_dist = dt
					best_idx  = ci
					best_flip = True

			if best_idx >= 0:
				matched_circles.add( best_idx )
				slider_map[ si ] = (best_idx, best_flip)

		return matched_circles, slider_map

	def _update_sliders(
		self,
		pred: C_PredictedFrame,
		dt_ms: float,
		prev_held: bool,
		slider_head_map: dict[ int, tuple[ int, bool ] ],
	):
		used_tracks: set[ int ] = set()
		match_thresh            = self.circle_radius_logic * 1.6

		for si, p_slider in enumerate( pred.sliders ):
			if len( p_slider.keypoints ) < 2: continue
			path_logic = [ self.to_logic( pt ) for pt in p_slider.keypoints ]

			head_anchor: tuple[ float, float ] | None = None
			if si in slider_head_map:
				ci, is_flipped = slider_head_map[ si ]
				if is_flipped:
					path_logic.reverse()
				head_anchor = self.to_logic( pred.circles[ ci ].screen_center_position )

			h_new = path_logic[ 0 ]
			t_new = path_logic[ -1 ]

			best_track: C_TrackedSlider | None = None
			best_dist                          = match_thresh
			for tr in self.sliders:
				if tr.track_id in used_tracks: continue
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
				if not best_track.head_hit and head_anchor is None:
					if math.hypot( t_new[ 0 ] - best_track.x, t_new[ 1 ] - best_track.y ) < math.hypot( h_new[ 0 ] - best_track.x, h_new[ 1 ] - best_track.y ):
						path_logic.reverse()

				best_track.last_seen_frame = self.frame_index
				if head_anchor is not None:
					best_track.head_seen_frame = self.frame_index
				best_track.update_path( path_logic, head_anchor )
			else:
				anchor_pos = head_anchor if head_anchor is not None else h_new
				promoted   = self._pop_circle_near( anchor_pos, self.circle_radius_logic * 0.85 )
				tid        = promoted.track_id if promoted is not None else self._new_id()
				tr         = C_TrackedSlider( tid, path_logic, promoted.created_time if promoted else self.current_time, self.frame_index, head_anchor )
				if promoted is not None:
					tr.start_time         = promoted.start_time
					tr.approach_scale     = promoted.approach_scale
					tr.last_approach_time = promoted.last_approach_time
					tr.approach_samples   = promoted.approach_samples
					tr.head_seen_frame    = self.frame_index
				else:
					tr.start_time = self.current_time + self.estimated_preempt_ms
				self.sliders.append( tr )
				used_tracks.add( tr.track_id )

		# 按下上升沿或按住期间滑条头消失时，立即确认 head_hit，不等 slider_ball 出现
		just_pressed = self.button_held and not prev_held
		head_hit_r   = self.circle_radius_logic * 1.15
		for tr in self.sliders:
			if tr.head_hit: continue
			in_head = math.hypot( self.cursor_logic[ 0 ] - tr.x, self.cursor_logic[ 1 ] - tr.y ) <= head_hit_r
			t_rem   = tr.start_time - self.current_time
			if just_pressed and in_head and t_rem <= 150.0:
				tr.mark_head_hit( self.current_time )
			elif self.button_held and in_head and tr.head_seen_frame < self.frame_index and t_rem <= 50.0:
				tr.mark_head_hit( self.current_time )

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

		# 关联滑条球（允许在 pred.sliders 偶发漏检时直接用滑条球续命）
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
				best_track.update_ball( b_logic, self.current_time, dt_ms, self.cursor_logic, self.button_held, self.circle_radius_logic )

	def _update_circles( self, pred_circles: list[ C_PredCircle ] ):
		used_tracks: set[ int ] = set()
		match_thresh            = self.circle_radius_logic * 0.8

		for p_circle in pred_circles:
			cx, cy = self.to_logic( p_circle.screen_center_position )

			# 若刚好压在已有未击打滑条的头上，同步锚定并刷新其 head_seen_frame，不新建独立圆圈
			attached_slider = next( (s for s in self.sliders if (not s.head_hit) and math.hypot( cx - s.x, cy - s.y ) <= match_thresh), None )
			if attached_slider is not None:
				attached_slider.x               = cx
				attached_slider.y               = cy
				attached_slider.head_seen_frame = self.frame_index
				attached_slider.last_seen_frame = self.frame_index
				continue

			best_track: C_TrackedCircle | None = None
			best_dist                          = match_thresh
			for tr in self.circles:
				if tr.track_id in used_tracks: continue
				d = math.hypot( cx - tr.x, cy - tr.y )
				if d <= best_dist:
					best_dist  = d
					best_track = tr

			if best_track is not None:
				used_tracks.add( best_track.track_id )
				best_track.x               = best_track.x * 0.5 + cx * 0.5
				best_track.y               = best_track.y * 0.5 + cy * 0.5
				best_track.last_seen_frame = self.frame_index
			else:
				tr            = C_TrackedCircle( self._new_id(), cx, cy, self.current_time, self.frame_index )
				tr.start_time = self.current_time + self.estimated_preempt_ms
				self.circles.append( tr )
				used_tracks.add( tr.track_id )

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

	def _update_approach_circles( self, pred: C_PredictedFrame ):
		candidates: list[ C_TrackedElement ] = [
			*self.circles,
			*(s for s in self.sliders if not s.head_hit),
		]
		if not candidates or not pred.approach_circles: return

		w, h       = float( pred.image_width ), float( pred.image_height )
		margin     = 3.0
		pairs: list[ tuple[ float, int, int, float ] ] = [ ]

		for ai, ac in enumerate( pred.approach_circles ):
			x1, y1, x2, y2 = ac.screen_box
			for ci, obj in enumerate( candidates ):
				sx, sy = self.to_screen( obj.position )
				if not (x1 <= sx <= x2 and y1 <= sy <= y2): continue

				# 仅使用未贴屏幕边缘的边计算真实无裁切半径与同心误差
				dists = [ ]
				if x1 > margin:     dists.append( sx - x1 )
				if x2 < w - margin: dists.append( x2 - sx )
				if y1 > margin:     dists.append( sy - y1 )
				if y2 < h - margin: dists.append( y2 - sy )

				est_r = float( np.mean( dists ) ) if dists else ac.radius
				err   = max( abs( d - est_r ) for d in dists ) if len( dists ) >= 2 else 0.0
				if est_r >= self.circle_radius_px * 0.85 and err <= self.circle_radius_px * 0.45:
					pairs.append( (err, ai, ci, est_r) )

		pairs.sort( key = lambda item: item[ 0 ] )
		used_ac: set[ int ]  = set()
		used_obj: set[ int ] = set()
		rate_updated         = False

		for _, ai, ci, est_r in pairs:
			if ai in used_ac or ci in used_obj: continue
			used_ac.add( ai )
			used_obj.add( ci )

			obj   = candidates[ ci ]
			scale = max( 1.0, est_r / self.circle_radius_px )
			obj.add_approach_sample( self.current_time, scale, self.shrink_rate )

			fitted = obj.fit_shrink_rate()
			if fitted is not None:
				self._shrink_rates.append( fitted )
				self.shrink_rate = float( np.median( self._shrink_rates ) )
				rate_updated     = True

		if rate_updated:
			for obj in candidates:
				obj.recompute_start_time( self.shrink_rate )

	def _prune_expired( self ):
		cutoff       = self.frame_index - self.max_missed_frames
		self.circles = [ c for c in self.circles if c.last_seen_frame >= cutoff ]
		self.sliders = [ s for s in self.sliders if s.last_seen_frame >= cutoff ]
		if self.spinner is not None and self.spinner.last_seen_frame < cutoff:
			self.spinner = None

	def _select_focus( self ) -> C_TrackedElement | None:
		# 滑条滑行中或转盘展开中始终保持焦点，直到结束
		active_hold: C_TrackedElement | None = next( (s for s in self.sliders if s.head_hit), None )
		if active_hold is None and self.spinner is not None and self.spinner.is_expanded:
			active_hold = self.spinner
		if active_hold is not None:
			return active_hold

		all_objs: list[ C_TrackedElement ] = [
			*self.circles,
			*(s for s in self.sliders if not s.head_hit),
		]
		if self.spinner is not None:
			all_objs.append( self.spinner )
		if not all_objs: return None
		return min( all_objs, key = lambda o: o.start_time )

	def _pop_circle_near( self, pos_logic: tuple[ float, float ], thresh: float ) -> C_TrackedCircle | None:
		best_idx  = -1
		best_dist = thresh
		for i, c in enumerate( self.circles ):
			d = math.hypot( pos_logic[ 0 ] - c.x, pos_logic[ 1 ] - c.y )
			if d <= best_dist:
				best_dist = d
				best_idx  = i
		return self.circles.pop( best_idx ) if best_idx >= 0 else None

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