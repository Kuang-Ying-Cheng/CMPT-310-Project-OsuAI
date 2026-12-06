from Utils.common_package_importer import *

import subprocess
import cv2
import numpy as np

from Objects.Osu.ExportedGameplay.ExportedGameplayVideo import *
from Objects.Osu.PredictedGameplay.PredictedElement import *
from Objects.YOLO.YoloDatasetExporter import E_YoloClass
from Objects.YOLO.YoloPredictor import *

__all__ = [ 'C_YoloVideoInspector' ]


class C_YoloVideoInspector:
	CLASS_COLORS: dict[ E_YoloClass, tuple[ int, int, int ] ] = {
		E_YoloClass.cursor         : (0, 0, 255),
		E_YoloClass.circle         : (0, 255, 0),
		E_YoloClass.approach_circle: (0, 255, 255),
		E_YoloClass.slider         : (255, 165, 0),
		E_YoloClass.slider_ball    : (0, 255, 255),
		E_YoloClass.reverse_arrow  : (255, 0, 255),
		E_YoloClass.spinner        : (255, 0, 0),
		E_YoloClass.spinner_pre    : (255, 128, 128),
	}

	def __init__(
		self,
		video: C_ExportedGameplayVideo,
		weights_path: str | Path | C_YoloPredictor,
		imgsz: int = 640,
		conf: float = 0.5,
		device: int | str = 0,
	):
		self.video     = video
		self.predictor = weights_path if isinstance( weights_path, C_YoloPredictor ) else C_YoloPredictor( weights_path, imgsz = imgsz, conf = conf, device = device )

	@property
	def conf( self ) -> float: return self.predictor.conf

	@conf.setter
	def conf( self, value: float ): self.predictor.conf = value

	def render_frame( self, image: np.ndarray, frame_index: int = 0 ) -> np.ndarray:
		pred = self.predictor.predict_frame( image, frame_index )
		img  = image.copy()

		for elem in pred.elements:
			x1, y1, x2, y2 = (int( round( v ) ) for v in elem.screen_box)
			color          = self.CLASS_COLORS[ elem.cls ]
			cx, cy         = int( round( elem.screen_center_x ) ), int( round( elem.screen_center_y ) )

			cv2.rectangle( img, (x1, y1), (x2, y2), color, 2 )
			cv2.putText( img, f'{elem.cls.name} {elem.conf:.2f}', (x1, max( 15, y1 - 5 )), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1 )

			if isinstance( elem, C_PredSlider ) and elem.keypoints:
				self._draw_slider_keypoints( img, elem.keypoints )
			elif elem.cls in (E_YoloClass.spinner, E_YoloClass.spinner_pre, E_YoloClass.cursor):
				cv2.drawMarker( img, (cx, cy), color, cv2.MARKER_CROSS, 20, 2 )
			else:
				cv2.circle( img, (cx, cy), 4, color, -1 )

		hud = f'Frame: {frame_index}/{self.video.frame_count} | Det: {len( pred )} | Conf: {self.conf:.2f} | Infer: {pred.infer_ms:.1f}ms'
		cv2.putText( img, hud, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2 )
		return img

	def show( self, start_index: int = 0 ):
		idx     = start_index
		playing = False
		total   = len( self.video )
		delay   = max( 1, int( 1000 / self.video.fps ) )
		title   = 'YOLO Inspector (Space: Play/Pause, A/D: +-1, Z/C: +-10, [/]: Conf, Q: Quit)'

		while True:
			image = self.video[ idx ]
			vis   = self.render_frame( image, idx )
			cv2.imshow( title, vis )

			key = cv2.waitKey( delay if playing else 0 ) & 0xFF
			if key in (ord( 'q' ), 27):
				break
			elif key == ord( ' ' ):
				playing = not playing
			elif key == ord( 'a' ):
				playing = False
				idx     = max( 0, idx - 1 )
			elif key == ord( 'd' ):
				playing = False
				idx     = min( total - 1, idx + 1 )
			elif key == ord( 'z' ):
				playing = False
				idx     = max( 0, idx - 10 )
			elif key == ord( 'c' ):
				playing = False
				idx     = min( total - 1, idx + 10 )
			elif key == ord( '[' ):
				self.conf = max( 0.05, round( self.conf - 0.05, 2 ) )
			elif key == ord( ']' ):
				self.conf = min( 0.95, round( self.conf + 0.05, 2 ) )
			elif playing:
				idx = min( total - 1, idx + 1 )
				if idx == total - 1: playing = False

		cv2.destroyAllWindows()

	def export_video( self, output_path: str | Path ):
		output_path = Path( output_path )
		output_path.parent.mkdir( parents = True, exist_ok = True )

		cmd  = [
			'ffmpeg', '-y',
			'-f', 'rawvideo',
			'-pixel_format', 'bgr24',
			'-video_size', f'{self.video.width}x{self.video.height}',
			'-framerate', str( self.video.fps ),
			'-i', 'pipe:0',
			'-c:v', 'libx264',
			'-preset', 'fast',
			'-bf', '0',
			'-pix_fmt', 'yuv420p',
			str( output_path ),
		]
		proc = subprocess.Popen( cmd, stdin = subprocess.PIPE )

		for idx, image in enumerate( self.video ):
			print( f'Inferring frame {idx}/{self.video.frame_count}...' )
			proc.stdin.write( self.render_frame( image, idx ).tobytes() )

		proc.stdin.close()
		proc.wait()
		print( f'Saved to: {output_path.resolve()}' )

	# region Drawing Helpers

	@staticmethod
	def _draw_slider_keypoints( img: np.ndarray, keypoints: list[ tuple[ float, float ] ] ):
		pts = np.asarray( keypoints, dtype = np.float32 ).round().astype( np.int32 )
		if len( pts ) >= 2:
			cv2.polylines( img, [ pts ], False, (255, 200, 0), 2 )

		for i, (kx, ky) in enumerate( pts ):
			cv2.circle( img, (int( kx ), int( ky )), 4, (255, 255, 0), -1 )
			cv2.putText( img, str( i ), (int( kx ) + 4, int( ky ) - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 255, 255), 1 )

	# endregion Drawing Helpers

	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment