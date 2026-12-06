from Utils.common_package_importer import *

import json

from Objects.Osu.ExportedGameplay.State.Frame import *

__all__ = [ 'C_ExportedGameplayState' ]


class C_ExportedGameplayState:

	def __init__( self, state_path: str | Path ):
		self.state_path = Path( state_path )

		with open( self.state_path, 'r', encoding = 'utf-8' ) as f:
			self.frames: list[ C_Frame ] = [ C_Frame( json.loads( line ) ) for line in f if line.strip() ]

		self.frame_count: int = len( self.frames )

	def get_frame( self, index: int ) -> C_Frame: return self.frames[ index ]

	# region Magic Methods

	def __len__( self ) -> int: return self.frame_count

	def __getitem__( self, index: int ) -> C_Frame: return self.frames[ index ]

	def __iter__( self ) -> Iterator[ C_Frame ]: return iter( self.frames )

	# endregion Magic Methods

	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment
