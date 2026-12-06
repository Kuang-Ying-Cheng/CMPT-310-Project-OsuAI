from Utils.common_package_importer import *

from Objects.Osu.ExportedGameplay.State.VisualElement import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.BeatmapElement import *



if TYPE_CHECKING:
	from Objects.Osu.ExportedGameplay.State.BeatmapElement.Slider import C_Slider

__all__ = [ 'T_SliderBall', 'C_SliderBall' ]

class T_SliderBall( TypedDict ):
	center_screen: Required[ tuple[ float, float ] ]
	alpha: Required[ float ]

class C_SliderBall( C_VisualCircle ):
	
	def __init__( self, raw_dict: T_SliderBall, parent: 'C_Slider' ):
		self.raw_dict = raw_dict
		self.parent = parent
	
	# region Dict Fields
	
	@property
	def center_screen( self ) -> tuple[ float, float ]: return self.raw_dict[ 'center_screen' ]
	
	@property
	def alpha( self ) -> float: return self.raw_dict[ 'alpha' ]
	
	# endregion Dict Fields
	
	# region C_VisualCircle

	@property
	def screen_visible( self ): return self.parent.screen_visible and self.alpha > 0.10

	@property
	def label_visible( self ): return self.parent.state == E_BeatmapElement_State.Idle and self.screen_visible
	
	@property
	def screen_x( self ): return self.screen_center_x - self.radius
	
	@property
	def screen_y( self ): return self.screen_center_y - self.radius
	
	@property
	def screen_center_x( self ): return self.screen_center_position[ 0 ]
	
	@property
	def screen_center_y( self ): return self.screen_center_position[ 1 ]
	
	@property
	def screen_center_position( self ): return self.center_screen
	
	@property
	def screen_width( self ): return self.radius * 2
	
	@property
	def screen_height( self ): return self.radius * 2
	
	@property
	def radius( self ): return self.parent.radius_screen
	
	# endregion C_VisualCircle
	
	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment