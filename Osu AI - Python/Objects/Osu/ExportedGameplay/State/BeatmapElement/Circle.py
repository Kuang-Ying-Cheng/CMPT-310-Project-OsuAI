
from Utils.common_package_importer import *

from Objects.Osu.ExportedGameplay.State.VisualElement import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.BeatmapElement import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.ApproachCircle import *



__all__ = [ 'T_Circle', 'C_Circle' ]

class T_Circle( T_BeatmapElement ):
	center_gamefield: Required[ tuple[ float, float ] ]
	bbox_screen: Required[ tuple[ float, float, float, float ] ]
	circle_alpha: Required[ float ]
	approach_alpha: Required[ float ]
	approach_scale: Required[ float ]
	time_preempt: Required[ float ]

class C_Circle( C_BeatmapElement, C_VisualCircle ):
	
	def __init__( self, raw_dict: T_Circle ):
		super().__init__( raw_dict )
		self.c_approach_circle = C_ApproachCircle( self )
	
	# region Dict Fields
	
	@property
	def raw_dict( self ) -> T_Circle: return cast( T_Circle, self._raw_dict )
	
	@property
	def center_gamefield( self ) -> tuple[ float, float ]: return self.raw_dict[ 'center_gamefield' ]
	
	@property
	def bbox_screen( self ) -> tuple[ float, float, float, float ]: return self.raw_dict[ 'bbox_screen' ]
	
	@property
	def circle_alpha( self ) -> float: return self.raw_dict[ 'circle_alpha' ]
	
	@property
	def approach_alpha( self ) -> float: return self.raw_dict[ 'approach_alpha' ]
	
	@property
	def approach_scale( self ) -> float: return self.raw_dict[ 'approach_scale' ]
	
	@property
	def time_preempt( self ) -> float: return self.raw_dict[ 'time_preempt' ]
	
	# endregion Dict Fields
	
	# region C_VisualCircle

	@property
	def screen_visible( self ): return self.alpha > 0 and self.circle_alpha > 0

	@property
	def label_visible( self ): return self.state == E_BeatmapElement_State.Idle and self.alpha > 0.20 and self.circle_alpha > 0.20
	
	@property
	def screen_x( self ): return self.bbox_screen[ 0 ]
	
	@property
	def screen_y( self ): return self.bbox_screen[ 1 ]
	
	@property
	def screen_width( self ): return self.bbox_screen[ 2 ]
	
	@property
	def screen_height( self ): return self.bbox_screen[ 3 ]
	
	@property
	def screen_center_x( self ): return self.screen_center_position[ 0 ]
	
	@property
	def screen_center_y( self ): return self.screen_center_position[ 1 ]
	
	@property
	def screen_center_position( self ): return self.center_screen
	
	# endregion C_VisualCircle
	
	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment