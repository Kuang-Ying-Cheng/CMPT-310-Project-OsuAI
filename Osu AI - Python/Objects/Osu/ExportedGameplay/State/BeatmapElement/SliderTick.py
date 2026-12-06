from Utils.common_package_importer import *

from Objects.Osu.ExportedGameplay.State.VisualElement import *



if TYPE_CHECKING:
	from Objects.Osu.ExportedGameplay.State.BeatmapElement.Slider import C_Slider

__all__ = [ 'T_SliderTick', 'C_SliderTick' ]

class T_SliderTick( TypedDict ):
	center_screen: Required[ tuple[ float, float ] ]
	alpha: Required[ float ]
	start_time: Required[ float ]
	is_present: Required[ bool ]
	judged: Required[ bool ]
	is_hit: Required[ bool ]

class C_SliderTick( C_VisualCircle ):
	BASE_SIZE = 12.0
	
	def __init__( self, raw_dict: T_SliderTick, parent: 'C_Slider' ):
		self.raw_dict = raw_dict
		self.parent = parent
	
	# region Dict Fields
	
	@property
	def center_screen( self ) -> tuple[ float, float ]: return self.raw_dict[ 'center_screen' ]
	
	@property
	def alpha( self ) -> float: return self.raw_dict[ 'alpha' ]
	
	@property
	def start_time( self ) -> float: return self.raw_dict[ 'start_time' ]
	
	@property
	def is_present( self ) -> bool: return self.raw_dict[ 'is_present' ]
	
	@property
	def judged( self ) -> bool: return self.raw_dict[ 'judged' ]
	
	@property
	def is_hit( self ) -> bool: return self.raw_dict[ 'is_hit' ]
	
	# endregion Dict Fields
	
	# region C_VisualCircle
	
	@property
	def screen_visible( self ): return self.parent.screen_visible and self.alpha > 0.05 and self.is_present
	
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
	def radius( self ): return self.parent.radius_screen * self.BASE_SIZE / 128.0
	
	# endregion C_VisualCircle
	
	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment