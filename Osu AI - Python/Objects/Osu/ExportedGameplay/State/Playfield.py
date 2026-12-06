from Utils.common_package_importer import *

from Objects.Osu.ExportedGameplay.State.VisualElement import *



__all__ = [ 'T_Playfield', 'C_Playfield' ]

class T_Playfield( TypedDict ):
	rect_screen: Required[ tuple[ float, float, float, float ] ]
	scale_to_screen: Required[ float ]

class C_Playfield( C_VisualRectangle ):
	
	def __init__( self, raw_dict: T_Playfield ):
		self.raw_dict = raw_dict
	
	def to_screen_position( self, logic_position: tuple[ float, float ] ) -> tuple[ float, float ]:
		return self.screen_x + logic_position[ 0 ] * self.screen_scale_factor, self.screen_y + logic_position[ 1 ] * self.screen_scale_factor
	
	def to_logic_position( self, screen_position: tuple[ float, float ] ) -> tuple[ float, float ]:
		return (screen_position[ 0 ] - self.screen_x) / self.screen_scale_factor, (screen_position[ 1 ] - self.screen_y) / self.screen_scale_factor
	
	# region Dict Fields
	
	@property
	def rect_screen( self ) -> tuple[ float, float, float, float ]: return self.raw_dict[ 'rect_screen' ]
	
	@property
	def screen_scale_factor( self ) -> float: return self.raw_dict[ 'scale_to_screen' ]
	
	# endregion Dict Fields
	
	# region C_VisualRectangle
	
	@property
	def screen_x( self ): return self.rect_screen[ 0 ]
	
	@property
	def screen_y( self ): return self.rect_screen[ 1 ]
	
	@property
	def screen_width( self ): return self.rect_screen[ 2 ]
	
	@property
	def screen_height( self ): return self.rect_screen[ 3 ]
	
	# endregion C_VisualRectangle
	
	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment