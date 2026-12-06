from Utils.common_package_importer import *

from Objects.Osu.ExportedGameplay.State.VisualElement import *
from Objects.Osu.ExportedGameplay.State.Playfield import *



__all__ = [ 'E_CursorAction', 'T_Cursor', 'C_Cursor' ]

class E_CursorAction( StrEnum ):
	LeftButton = 'LeftButton'
	RightButton = 'RightButton'
	Smoke = 'Smoke'

class T_Cursor( TypedDict ):
	screen_pos: Required[ tuple[ float, float ] ]
	gamefield_pos: Required[ tuple[ float, float ] ]
	scale: Required[ float ]
	expanded_scale: Required[ float ]
	visible: Required[ bool ]
	pressed_actions: Required[ list[ E_CursorAction ] ]

class C_Cursor( C_VisualCircle ):
	BASE_SIZE = 28.0
	
	def __init__( self, raw_dict: T_Cursor, playfield: C_Playfield ):
		self.raw_dict = raw_dict
		self.size = self.BASE_SIZE * self.scale * self.scale_click * playfield.screen_scale_factor
	
	@property
	def logic_position( self ) -> tuple[ float, float ]: return self.raw_dict[ 'gamefield_pos' ]
	
	@property
	def scale( self ) -> float: return self.raw_dict[ 'scale' ]
	
	@property
	def scale_click( self ) -> float: return self.raw_dict[ 'expanded_scale' ]
	
	@property
	def visible( self ) -> bool: return self.raw_dict[ 'visible' ]
	
	@property
	def actions( self ) -> set[ E_CursorAction ]: return set( self.raw_dict[ 'pressed_actions' ] )
	
	# region C_VisualCircle

	@property
	def screen_visible( self ): return self.visible

	@property
	def label_visible( self ): return self.visible
	
	@property
	def screen_x( self ): return self.screen_center_x - self.size / 2
	
	@property
	def screen_y( self ): return self.screen_center_y - self.size / 2
	
	@property
	def screen_center_x( self ): return self.screen_center_position[ 0 ]
	
	@property
	def screen_center_y( self ): return self.screen_center_position[ 1 ]
	
	@property
	def screen_center_position( self ): return self.raw_dict[ 'screen_pos' ]
	
	@property
	def screen_width( self ): return self.size
	
	@property
	def screen_height( self ): return self.size
	
	# endregion C_VisualCircle
	
	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment