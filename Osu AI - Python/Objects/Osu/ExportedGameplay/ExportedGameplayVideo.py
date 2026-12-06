from Utils.common_package_importer import *

import cv2
import numpy as np

__all__ = [ 'C_ExportedGameplayVideo' ]


class C_ExportedGameplayVideo:

	def __init__( self, video_path: str | Path ):
		self.video_path  = Path( video_path )
		self._cap        = cv2.VideoCapture( str( self.video_path ) )
		self._next_index = 0

		self.fps: float       = float( self._cap.get( cv2.CAP_PROP_FPS ) )
		self.width: int       = int( self._cap.get( cv2.CAP_PROP_FRAME_WIDTH ) )
		self.height: int      = int( self._cap.get( cv2.CAP_PROP_FRAME_HEIGHT ) )
		self.frame_count: int = int( self._cap.get( cv2.CAP_PROP_FRAME_COUNT ) )

	def get_image( self, index: int ) -> np.ndarray:
		if index != self._next_index: self._cap.set( cv2.CAP_PROP_POS_FRAMES, index )
		ret, image = self._cap.read()
		assert ret
		self._next_index = index + 1
		return image

	def close( self ): self._cap.release()

	# region Magic Methods

	def __len__( self ) -> int: return self.frame_count

	def __getitem__( self, index: int ) -> np.ndarray: return self.get_image( index )

	def __iter__( self ) -> Iterator[ np.ndarray ]:
		if self._next_index != 0:
			self._cap.release()
			self._cap        = cv2.VideoCapture( str( self.video_path ) )
			self._next_index = 0

		while True:
			ret, image = self._cap.read()
			if not ret: break
			self._next_index += 1
			yield image

	def __enter__( self ) -> 'C_ExportedGameplayVideo': return self

	def __exit__( self, exc_type, exc_val, exc_tb ): self.close()

	# endregion Magic Methods

	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment
