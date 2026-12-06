from Utils.common_package_importer import *

from Objects.Osu.ExportedGameplay.State.VisualElement import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.BeatmapElement import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.ApproachCircle import *



if TYPE_CHECKING:
	from Objects.Osu.ExportedGameplay.State.BeatmapElement.Slider import C_Slider

__all__ = [ 'T_SliderHead', 'C_SliderHead' ]

class T_SliderHead( TypedDict ):
	center_screen: Required[ tuple[ float, float ] ]
	alpha: Required[ float ]
	circle_alpha: Required[ float ]
	approach_alpha: Required[ float ]
	approach_scale: Required[ float ]
	judged: Required[ bool ]
	is_hit: Required[ bool ]
	state: Required[ E_BeatmapElement_State ]

class C_SliderHead( C_VisualCircle ):
	
	def __init__( self, raw_dict: T_SliderHead, parent: 'C_Slider' ):
		self.raw_dict = raw_dict
		self.parent = parent
		self.c_approach_circle = C_ApproachCircle( self )
	
	# region Dict Fields
	
	@property
	def center_screen( self ) -> tuple[ float, float ]: return self.raw_dict[ 'center_screen' ]
	
	@property
	def alpha( self ) -> float: return self.raw_dict[ 'alpha' ]
	
	@property
	def circle_alpha( self ) -> float: return self.raw_dict[ 'circle_alpha' ]
	
	@property
	def approach_alpha( self ) -> float: return self.raw_dict[ 'approach_alpha' ]
	
	@property
	def approach_scale( self ) -> float: return self.raw_dict[ 'approach_scale' ]
	
	@property
	def judged( self ) -> bool: return self.raw_dict[ 'judged' ]
	
	@property
	def is_hit( self ) -> bool: return self.raw_dict[ 'is_hit' ]
	
	@property
	def state( self ) -> E_BeatmapElement_State: return self.raw_dict[ 'state' ]
	
	# endregion Dict Fields
	
	# region C_VisualCircle

	@property
	def screen_visible( self ): return self.parent.screen_visible and self.alpha > 0 and self.circle_alpha > 0

	@property
	def label_visible( self ): return self.parent.state == E_BeatmapElement_State.Idle and self.state == E_BeatmapElement_State.Idle and self.alpha > 0.20 and self.circle_alpha > 0.20
	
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