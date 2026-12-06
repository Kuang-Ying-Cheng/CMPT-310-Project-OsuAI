from Utils.common_package_importer import *

from Objects.Osu.ExportedGameplay.State.VisualElement import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.BeatmapElement import *

if TYPE_CHECKING:
	from Objects.Osu.ExportedGameplay.State.BeatmapElement.Slider import C_Slider

__all__ = [ 'T_SliderRepeat', 'C_SliderRepeat' ]


class T_SliderRepeat( TypedDict ):
	repeat_index: Required[ int ]
	center_screen: Required[ tuple[ float, float ] ]
	alpha: Required[ float ]
	arrow_alpha: Required[ float ]
	rotation: Required[ float ]
	is_present: Required[ bool ]
	judged: Required[ bool ]
	is_hit: Required[ bool ]


class C_SliderRepeat( C_VisualRectangle ):

	def __init__( self, raw_dict: T_SliderRepeat, parent: 'C_Slider' ):
		self.raw_dict = raw_dict
		self.parent   = parent

	@property
	def is_at_end( self ) -> bool: return self.repeat_index % 2 == 0

	# region Dict Fields

	@property
	def repeat_index( self ) -> int: return self.raw_dict[ 'repeat_index' ]

	@property
	def center_screen( self ) -> tuple[ float, float ]: return self.raw_dict[ 'center_screen' ]

	@property
	def alpha( self ) -> float: return self.raw_dict[ 'alpha' ]

	@property
	def arrow_alpha( self ) -> float: return self.raw_dict[ 'arrow_alpha' ]

	@property
	def rotation( self ) -> float: return self.raw_dict[ 'rotation' ]

	@property
	def is_present( self ) -> bool: return self.raw_dict[ 'is_present' ]

	@property
	def judged( self ) -> bool: return self.raw_dict[ 'judged' ]

	@property
	def is_hit( self ) -> bool: return self.raw_dict[ 'is_hit' ]

	# endregion Dict Fields

	# region C_VisualRectangle

	@property
	def screen_visible( self ): return self.parent.screen_visible and self.alpha > 0 and self.arrow_alpha > 0

	@property
	def label_visible( self ): return self.parent.state == E_BeatmapElement_State.Idle and not self.judged and self.alpha > 0.35 and self.arrow_alpha > 0.35

	@property
	def screen_x( self ): return self.screen_center_x - self.parent.radius_screen

	@property
	def screen_y( self ): return self.screen_center_y - self.parent.radius_screen

	@property
	def screen_center_x( self ): return self.screen_center_position[ 0 ]

	@property
	def screen_center_y( self ): return self.screen_center_position[ 1 ]

	@property
	def screen_center_position( self ): return self.center_screen

	@property
	def screen_width( self ): return self.parent.radius_screen * 2

	@property
	def screen_height( self ): return self.parent.radius_screen * 2

	# endregion C_VisualRectangle

	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment
