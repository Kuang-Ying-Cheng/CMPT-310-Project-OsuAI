from Utils.common_package_importer import *

import math
import numpy as np

__all__ = [
	'E_TrackedKind',
	'C_TrackedElement',
	'C_TrackedCircle',
	'C_TrackedSlider',
	'C_TrackedSpinner',
]


class E_TrackedKind( StrEnum ):
	circle  = 'circle'
	slider  = 'slider'
	spinner = 'spinner'


class C_TrackedElement( ABC ):

	def __init__( self, track_id: int, kind: E_TrackedKind, x: float, y: float, created_time: float, last_seen_frame: int ):
		self.track_id                                        = track_id
		self.kind                                            = kind
		self.x                                               = x
		self.y                                               = y
		self.created_time                                    = created_time
		self.last_seen_frame                                 = last_seen_frame
		self.start_time                                      = created_time + 750.0
		self.approach_scale: float | None                    = None
		self.last_approach_time: float | None                = None
		self.approach_samples: list[ tuple[ float, float ] ] = [ ]

	@property
	def position( self ) -> tuple[ float, float ]: return self.x, self.y

	@property
	def current_target_pos( self ) -> tuple[ float, float ]: return self.x, self.y

	@property
	def endpoint_pos( self ) -> tuple[ float, float ]: return self.x, self.y

	@property
	def estimated_duration( self ) -> float: return 0.0

	@property
	def spans( self ) -> int: return 1

	def predict_approach_scale( self, time_ms: float, shrink_rate: float ) -> float:
		if self.approach_scale is not None and self.last_approach_time is not None:
			return max( 1.0, self.approach_scale - shrink_rate * max( 0.0, time_ms - self.last_approach_time ) )
		return 1.0 + max( 0.0, self.start_time - time_ms ) * shrink_rate

	def add_approach_sample( self, time_ms: float, scale: float, shrink_rate: float ):
		self.approach_scale     = scale
		self.last_approach_time = time_ms
		if 1.15 <= scale <= 3.85:
			self.approach_samples.append( (time_ms, scale) )

		est_start = time_ms + (scale - 1.0) / shrink_rate
		if len( self.approach_samples ) <= 1:
			self.start_time = est_start
		else:
			self.start_time = self.start_time * 0.3 + est_start * 0.7

	def recompute_start_time( self, shrink_rate: float ):
		if self.approach_scale is not None and self.last_approach_time is not None:
			self.start_time = self.last_approach_time + (self.approach_scale - 1.0) / shrink_rate

	def fit_shrink_rate( self ) -> float | None:
		if len( self.approach_samples ) < 3: return None
		ts = np.asarray( [ s[ 0 ] for s in self.approach_samples ], dtype = np.float64 )
		ys = np.asarray( [ s[ 1 ] for s in self.approach_samples ], dtype = np.float64 )
		if ts[ -1 ] - ts[ 0 ] < 50.0: return None

		t_mean = float( np.mean( ts ) )
		y_mean = float( np.mean( ys ) )
		var_t  = float( np.sum( (ts - t_mean) ** 2 ) )
		if var_t < 1e-6: return None

		slope = -float( np.sum( (ts - t_mean) * (ys - y_mean) ) ) / var_t
		return slope if 0.001 <= slope <= 0.015 else None


class C_TrackedCircle( C_TrackedElement ):

	def __init__( self, track_id: int, x: float, y: float, created_time: float, last_seen_frame: int ):
		super().__init__( track_id, E_TrackedKind.circle, x, y, created_time, last_seen_frame )


class C_TrackedSlider( C_TrackedElement ):

	def __init__(
		self,
		track_id: int,
		path_logic: list[ tuple[ float, float ] ],
		created_time: float,
		last_seen_frame: int,
		head_anchor: tuple[ float, float ] | None = None,
	):
		hx, hy = head_anchor if head_anchor is not None else path_logic[ 0 ]
		super().__init__( track_id, E_TrackedKind.slider, hx, hy, created_time, last_seen_frame )

		self.path_logic                                   = path_logic
		self.full_path_logic                              = list( path_logic )
		self.head_hit                                     = False
		self.ball_seen_frame                              = -1
		self.ball_pos                                     = (hx, hy)
		self.ball_progress                                = 0.0
		self.completed_spans                              = 0
		self._spans                                       = 1
		self.has_reverse_arrow                            = False
		self.tracked_ms                                   = 0.0
		self.span_duration_ms                             = 500.0
		self._ball_samples: list[ tuple[ float, float ] ] = [ ]

	@property
	def current_target_pos( self ) -> tuple[ float, float ]:
		return self.ball_pos if self.head_hit else (self.x, self.y)

	@property
	def endpoint_pos( self ) -> tuple[ float, float ]:
		return self.full_path_logic[ -1 ] if self.full_path_logic else (self.x, self.y)

	@property
	def spans( self ) -> int: return self._spans

	@property
	def estimated_duration( self ) -> float: return self.span_duration_ms * self._spans

	@property
	def visible_length( self ) -> float: return self.polyline_length( self.path_logic )

	@staticmethod
	def polyline_length( pts: list[ tuple[ float, float ] ] ) -> float:
		if len( pts ) < 2: return 0.0
		arr = np.asarray( pts, dtype = np.float32 )
		return float( np.sum( np.linalg.norm( arr[ 1: ] - arr[ :-1 ], axis = 1 ) ) )

	def mark_head_hit( self, time_ms: float ):
		if self.head_hit: return
		self.head_hit   = True
		self.start_time = min( self.start_time, time_ms )
		self.ball_pos   = (self.x, self.y)

	def update_path( self, path_logic: list[ tuple[ float, float ] ] ):
		self.path_logic = path_logic
		if not self.head_hit:
			self.full_path_logic = list( path_logic )

	def update_ball( self, ball_pos: tuple[ float, float ], time_ms: float, dt_ms: float, cursor_logic: tuple[ float, float ], button_held: bool, hit_radius_logic: float ):
		self.mark_head_hit( time_ms )

		self.ball_pos = ball_pos
		path_p        = self._project_progress( ball_pos )

		if self.has_reverse_arrow:
			self._spans = max( self._spans, self.completed_spans + 2 )
			if self.completed_spans % 2 == 0 and path_p >= 0.92 and self._ball_samples and path_p < self._ball_samples[ -1 ][ 1 ]:
				self.completed_spans += 1
				self._ball_samples.clear()
			elif self.completed_spans % 2 == 1 and path_p <= 0.08 and self._ball_samples and path_p > self._ball_samples[ -1 ][ 1 ]:
				self.completed_spans += 1
				self._ball_samples.clear()

		span_p = (1.0 - path_p) if (self.completed_spans % 2 == 1) else path_p
		self._ball_samples.append( (time_ms, span_p) )

		if len( self._ball_samples ) >= 3:
			t0, p0 = self._ball_samples[ 0 ]
			t1, p1 = self._ball_samples[ -1 ]
			if t1 - t0 >= 40.0 and p1 - p0 > 0.05:
				self.span_duration_ms = max( 80.0, min( (t1 - t0) / (p1 - p0), 8000.0 ) )

		self.ball_progress = float( np.clip( (self.completed_spans + span_p) / self._spans, 0.0, 1.0 ) )

		if button_held and math.hypot( cursor_logic[ 0 ] - ball_pos[ 0 ], cursor_logic[ 1 ] - ball_pos[ 1 ] ) <= hit_radius_logic * 2.4:
			self.tracked_ms += dt_ms

	def _project_progress( self, pos: tuple[ float, float ] ) -> float:
		if len( self.full_path_logic ) < 2: return 0.0
		pts   = np.asarray( self.full_path_logic, dtype = np.float32 )
		p     = np.asarray( pos, dtype = np.float32 )
		segs  = pts[ 1: ] - pts[ :-1 ]
		lens  = np.linalg.norm( segs, axis = 1 )
		total = float( np.sum( lens ) )
		if total < 1e-6: return 0.0

		best_dist = float( 'inf' )
		best_arc  = 0.0
		cum_arc   = 0.0
		for i in range( len( segs ) ):
			seg_len = float( lens[ i ] )
			t       = float( np.clip( np.dot( p - pts[ i ], segs[ i ] ) / (seg_len * seg_len), 0.0, 1.0 ) ) if seg_len > 1e-6 else 0.0
			proj    = pts[ i ] + t * segs[ i ]
			d       = float( np.linalg.norm( p - proj ) )
			if d < best_dist:
				best_dist = d
				best_arc  = cum_arc + t * seg_len
			cum_arc += seg_len

		return best_arc / total


class C_TrackedSpinner( C_TrackedElement ):

	def __init__( self, track_id: int, x: float, y: float, created_time: float, last_seen_frame: int, is_expanded: bool, preempt_ms: float ):
		super().__init__( track_id, E_TrackedKind.spinner, x, y, created_time, last_seen_frame )
		self.is_expanded  = is_expanded
		self.start_time   = created_time if is_expanded else created_time + preempt_ms * 0.5
		self.rotation     = 0.0
		self._duration_ms = 2000.0

	@property
	def estimated_duration( self ) -> float: return self._duration_ms

	def accumulate_rotation( self, old_cursor: tuple[ float, float ], new_cursor: tuple[ float, float ], old_held: bool, new_held: bool ):
		if not (self.is_expanded and old_held and new_held): return
		bx, by  = old_cursor[ 0 ] - self.x, old_cursor[ 1 ] - self.y
		ax, ay  = new_cursor[ 0 ] - self.x, new_cursor[ 1 ] - self.y
		sx, sy  = ax - bx, ay - by
		len_sq  = sx * sx + sy * sy
		frac    = float( np.clip( -(bx * sx + by * sy) / len_sq, 0.0, 1.0 ) ) if len_sq > 1e-6 else 0.0
		closest = math.hypot( bx + frac * sx, by + frac * sy )
		if closest < 30.0: return

		delta          = math.atan2( ay, ax ) - math.atan2( by, bx )
		delta          = (delta + math.pi) % (2.0 * math.pi) - math.pi
		self.rotation += delta
