from Utils.common_package_importer import *

from Objects.Osu.ExportedGameplay.State.VisualElement import *



if TYPE_CHECKING:
	from Objects.Osu.ExportedGameplay.State.BeatmapElement.Slider import C_Slider

__all__ = [ 'C_SliderFollowCircle' ]

class C_SliderFollowCircle( C_VisualCircle ):
	
	def __init__( self, parent: 'C_Slider' ): self.parent = parent
	
	# region C_VisualCircle
	
	@property
	def screen_visible( self ): return self.parent.tracking and self.parent.c_ball.screen_visible
	
	@property
	def screen_x( self ): return self.screen_center_x - self.radius
	
	@property
	def screen_y( self ): return self.screen_center_y - self.radius
	
	@property
	def screen_center_x( self ): return self.parent.c_ball.screen_center_x
	
	@property
	def screen_center_y( self ): return self.parent.c_ball.screen_center_y
	
	@property
	def screen_center_position( self ): return self.parent.c_ball.screen_center_position
	
	@property
	def screen_width( self ): return self.radius * 2
	
	@property
	def screen_height( self ): return self.radius * 2
	
	@property
	def radius( self ): return self.parent.radius_screen * 2.4
	
	# endregion C_VisualCircle
	
	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment