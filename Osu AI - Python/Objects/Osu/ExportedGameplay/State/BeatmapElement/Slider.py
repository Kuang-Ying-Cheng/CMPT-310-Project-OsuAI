from Utils.common_package_importer import *

from Objects.Osu.ExportedGameplay.State.VisualElement import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.BeatmapElement import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.SliderHead import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.SliderTail import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.SliderBall import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.SliderFollowCircle import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.SliderRepeat import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.SliderTick import *

import numpy as np

__all__ = [ 'T_Slider', 'C_Slider' ]


class T_Slider( T_BeatmapElement ):
	center_gamefield: Required[ tuple[ float, float ] ]
	end_screen: Required[ tuple[ float, float ] ]
	body_quad_screen: Required[ tuple[ float, float, float, float ] ]
	body_alpha: Required[ float ]
	span_count: Required[ int ]
	current_span: Required[ int ]
	span_progress: Required[ float ]
	completion_progress: Required[ float ]
	repeat_count: Required[ int ]
	snaked_start: Required[ float | None ]
	snaked_end: Required[ float | None ]
	curve_screen: Required[ list[ tuple[ float, float ] ] | None ]
	tracking: Required[ bool ]
	head: Required[ T_SliderHead ]
	tail: Required[ T_SliderTail ]
	ball: Required[ T_SliderBall ]
	repeats: Required[ list[ T_SliderRepeat ] ]
	ticks: Required[ list[ T_SliderTick ] ]


class C_Slider( C_BeatmapElement, C_VisualRectangle ):

	def __init__( self, raw_dict: T_Slider ):
		super().__init__( raw_dict )

		if nodes := self.curve_screen:
			radius           = self.radius_screen
			self._screen_box = min( node[ 0 ] - radius for node in nodes ), min( node[ 1 ] - radius for node in nodes ), max( node[ 0 ] + radius for node in nodes ), max( node[ 1 ] + radius for node in nodes )
		else:
			x, y, w, h       = self.body_quad_screen
			self._screen_box = x, y, x + w, y + h

		self.c_head          = C_SliderHead( self.head, self )
		self.c_tail          = C_SliderTail( self.tail, self )
		self.c_ball          = C_SliderBall( self.ball, self )
		self.c_follow_circle = C_SliderFollowCircle( self )
		self.c_repeats       = [ C_SliderRepeat( repeat, self ) for repeat in self.repeats ]
		self.c_ticks         = [ C_SliderTick( tick, self ) for tick in self.ticks ]

	@property
	def is_reversing( self ) -> bool: return self.current_span % 2 == 1

	def resample_curve( self, k: int = 9, follow_direction: bool = False ) -> list[ tuple[ float, float ] ]:
		if not self.curve_screen:
			return [ ]
		pts = np.asarray( self.curve_screen, dtype = np.float32 )
		if follow_direction and self.is_reversing:
			pts = pts[ ::-1 ]
		if len( pts ) == 1:
			return [ (float( pts[ 0, 0 ] ), float( pts[ 0, 1 ] )) ] * k

		segs  = np.linalg.norm( pts[ 1: ] - pts[ :-1 ], axis = 1 )
		cum   = np.concatenate( ([ 0.0 ], np.cumsum( segs )) )
		total = cum[ -1 ]
		if total < 1e-6:
			return [ (float( pts[ 0, 0 ] ), float( pts[ 0, 1 ] )) ] * k

		targets = np.linspace( 0.0, total, k )
		xs      = np.interp( targets, cum, pts[ :, 0 ] )
		ys      = np.interp( targets, cum, pts[ :, 1 ] )
		return [ (float( x ), float( y )) for x, y in zip( xs, ys ) ]

	# region Dict Fields

	@property
	def raw_dict( self ) -> T_Slider:
		return cast( T_Slider, self._raw_dict )

	@property
	def center_gamefield( self ) -> tuple[ float, float ]:
		return self.raw_dict[ 'center_gamefield' ]

	@property
	def end_screen( self ) -> tuple[ float, float ]:
		return self.raw_dict[ 'end_screen' ]

	@property
	def body_quad_screen( self ) -> tuple[ float, float, float, float ]:
		return self.raw_dict[ 'body_quad_screen' ]

	@property
	def body_alpha( self ) -> float:
		return self.raw_dict[ 'body_alpha' ]

	@property
	def span_count( self ) -> int:
		return self.raw_dict[ 'span_count' ]

	@property
	def current_span( self ) -> int:
		return self.raw_dict[ 'current_span' ]

	@property
	def span_progress( self ) -> float:
		return self.raw_dict[ 'span_progress' ]

	@property
	def completion_progress( self ) -> float:
		return self.raw_dict[ 'completion_progress' ]

	@property
	def repeat_count( self ) -> int:
		return self.raw_dict[ 'repeat_count' ]

	@property
	def snaked_start( self ) -> float | None:
		return self.raw_dict[ 'snaked_start' ]

	@property
	def snaked_end( self ) -> float | None:
		return self.raw_dict[ 'snaked_end' ]

	@property
	def curve_screen( self ) -> list[ tuple[ float, float ] ] | None:
		return self.raw_dict[ 'curve_screen' ]

	@property
	def tracking( self ) -> bool:
		return self.raw_dict[ 'tracking' ]

	@property
	def head( self ) -> T_SliderHead:
		return self.raw_dict[ 'head' ]

	@property
	def tail( self ) -> T_SliderTail:
		return self.raw_dict[ 'tail' ]

	@property
	def ball( self ) -> T_SliderBall:
		return self.raw_dict[ 'ball' ]

	@property
	def repeats( self ) -> list[ T_SliderRepeat ]:
		return self.raw_dict[ 'repeats' ]

	@property
	def ticks( self ) -> list[ T_SliderTick ]:
		return self.raw_dict[ 'ticks' ]

	# endregion Dict Fields

	# region C_VisualRectangle

	@property
	def screen_visible( self ): return self.alpha > 0 and self.body_alpha > 0

	@property
	def label_visible( self ): return self.state == E_BeatmapElement_State.Idle and bool( nodes := self.curve_screen ) and len( nodes ) >= 2 and self.alpha > 0.35 and self.body_alpha > 0.35

	@property
	def screen_x( self ):
		return self.screen_box[ 0 ]

	@property
	def screen_y( self ):
		return self.screen_box[ 1 ]

	@property
	def screen_width( self ):
		return self.screen_box[ 2 ] - self.screen_box[ 0 ]

	@property
	def screen_height( self ):
		return self.screen_box[ 3 ] - self.screen_box[ 1 ]

	@property
	def screen_box( self ) -> tuple[ float, float, float, float ]:
		return self._screen_box

	# endregion C_VisualRectangle

	def _format_dummy_( self ):
		...  # At end of class to correct PyCharm auto tab of above region comment
