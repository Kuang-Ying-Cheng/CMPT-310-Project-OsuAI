from Utils.common_package_importer import *

import numpy as np

from Objects.Osu.ExportedGameplay.ExportedGameplayVideo import *
from Objects.Osu.ExportedGameplay.State.ExportedGameplayState import *
from Objects.Osu.ExportedGameplay.State.Frame import *

__all__ = [ 'C_ExportedGameplay' ]


class C_ExportedGameplay:

	def __init__( self, video_path: str | Path, state_path: str | Path | None = None ):
		self.video_path = Path( video_path )
		self.state_path = Path( state_path ) if state_path is not None else self.video_path.with_suffix( '.jsonl' )

		self.c_video     = C_ExportedGameplayVideo( self.video_path )
		self.c_state     = C_ExportedGameplayState( self.state_path )
		self.frame_count = min( self.c_video.frame_count, self.c_state.frame_count )

	@property
	def fps( self ) -> float: return self.c_video.fps

	@property
	def width( self ) -> int: return self.c_video.width

	@property
	def height( self ) -> int: return self.c_video.height

	def get_pair( self, index: int ) -> tuple[ np.ndarray, C_Frame ]: return self.c_video.get_image( index ), self.c_state.get_frame( index )

	def close( self ): self.c_video.close()

	# region Magic Methods

	def __len__( self ) -> int: return self.frame_count

	def __getitem__( self, index: int ) -> tuple[ np.ndarray, C_Frame ]: return self.get_pair( index )

	def __iter__( self ) -> Iterator[ tuple[ np.ndarray, C_Frame ] ]:
		for i in range( self.frame_count ): yield self.get_pair( i )

	def __enter__( self ) -> 'C_ExportedGameplay': return self

	def __exit__( self, exc_type, exc_val, exc_tb ): self.close()

	# endregion Magic Methods

	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment
