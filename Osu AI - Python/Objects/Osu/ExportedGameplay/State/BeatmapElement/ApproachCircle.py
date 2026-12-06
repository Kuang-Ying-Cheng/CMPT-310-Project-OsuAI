from Utils.common_package_importer import *

from Objects.Osu.ExportedGameplay.State.VisualElement import *



if TYPE_CHECKING:
	from Objects.Osu.ExportedGameplay.State.BeatmapElement.Circle import C_Circle
	from Objects.Osu.ExportedGameplay.State.BeatmapElement.SliderHead import C_SliderHead

__all__ = [ 'C_ApproachCircle' ]

class C_ApproachCircle( C_VisualCircle ):
	
	def __init__( self, parent: 'C_Circle | C_SliderHead' ): self.parent = parent
	
	# region C_VisualCircle
	
	@property
	def screen_visible( self ): return self.parent.screen_visible and self.parent.approach_alpha > 0

	@property
	def label_visible( self ): return self.parent.label_visible and self.parent.approach_alpha > 0.20
	
	@property
	def screen_x( self ): return self.screen_center_x - self.radius
	
	@property
	def screen_y( self ): return self.screen_center_y - self.radius
	
	@property
	def screen_center_x( self ): return self.parent.screen_center_x
	
	@property
	def screen_center_y( self ): return self.parent.screen_center_y
	
	@property
	def screen_center_position( self ): return self.parent.screen_center_position
	
	@property
	def screen_width( self ): return self.radius * 2
	
	@property
	def screen_height( self ): return self.radius * 2
	
	@property
	def radius( self ): return self.parent.radius * self.parent.approach_scale
	
	# endregion C_VisualCircle
	
	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment