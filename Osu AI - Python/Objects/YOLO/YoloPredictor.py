from Utils.common_package_importer import *

import time
import numpy as np
from ultralytics import YOLO

from Objects.YOLO.YoloDatasetExporter import E_YoloClass
from Objects.Osu.PredictedGameplay.PredictedElement import *
from Objects.Osu.PredictedGameplay.PredictedElement import C_PredCircle
from Objects.Osu.PredictedGameplay.PredictedFrame import *

__all__ = [ 'C_YoloPredictor' ]


class C_YoloPredictor:

	def __init__(
		self,
		weights_path: str | Path,
		imgsz: int = 640,
		conf: float = 0.5,
		device: int | str = 0,
		quantize: int | str | None = None,
		warmup: bool = True,
	):
		self.weights_path = Path( weights_path )
		self.model        = YOLO( str( self.weights_path ) )
		self.imgsz        = imgsz
		self.conf         = conf
		self.device       = device
		self.quantize     = quantize

		if warmup: self.warmup()

	def warmup( self, height: int = 600, width: int = 800 ):
		self.model.predict(
			np.zeros( (height, width, 3), dtype = np.uint8 ),
			imgsz    = self.imgsz,
			conf     = self.conf,
			device   = self.device,
			quantize = self.quantize,
			verbose  = False,
		)

	def predict_frame( self, image: np.ndarray, frame_index: int = 0 ) -> C_PredictedFrame:
		t0     = time.perf_counter()
		result = self.model.predict(
			image,
			imgsz    = self.imgsz,
			conf     = self.conf,
			device   = self.device,
			quantize = self.quantize,
			verbose  = False,
		)[ 0 ]
		ms     = (time.perf_counter() - t0) * 1000.0
		return self._build_frame( result, frame_index, ms )

	def predict_batch( self, images: list[ np.ndarray ], start_index: int = 0 ) -> list[ C_PredictedFrame ]:
		t0      = time.perf_counter()
		results = self.model.predict(
			images,
			imgsz    = self.imgsz,
			conf     = self.conf,
			device   = self.device,
			quantize = self.quantize,
			verbose  = False,
		)
		ms      = (time.perf_counter() - t0) * 1000.0 / max( 1, len( results ) )
		return [ self._build_frame( res, start_index + i, ms ) for i, res in enumerate( results ) ]

	def _build_frame( self, result, frame_index: int, infer_ms: float ) -> C_PredictedFrame:
		h, w     = result.orig_shape
		boxes    = result.boxes
		elements: list[ C_PredictedElement ] = [ ]

		if len( boxes ) > 0:
			xyxy      = boxes.xyxy.cpu().numpy()
			classes   = boxes.cls.cpu().numpy().astype( int )
			confs     = boxes.conf.cpu().numpy()
			kpts_xy   = result.keypoints.xy.cpu().numpy() if result.keypoints is not None else None
			kpts_conf = result.keypoints.conf.cpu().numpy() if (result.keypoints is not None and result.keypoints.conf is not None) else None

			for i in range( len( boxes ) ):
				cls   = E_YoloClass( int( classes[ i ] ) )
				score = float( confs[ i ] )
				box   = (float( xyxy[ i, 0 ] ), float( xyxy[ i, 1 ] ), float( xyxy[ i, 2 ] ), float( xyxy[ i, 3 ] ))

				match cls:
					case E_YoloClass.cursor:          elem = C_PredCursor( cls, score, box )
					case E_YoloClass.circle:          elem = C_PredCircle( cls, score, box )
					case E_YoloClass.approach_circle: elem = C_PredApproachCircle( cls, score, box )
					case E_YoloClass.slider_ball:     elem = C_PredSliderBall( cls, score, box )
					case E_YoloClass.reverse_arrow:   elem = C_PredReverseArrow( cls, score, box )
					case E_YoloClass.spinner:         elem = C_PredSpinner( cls, score, box )
					case E_YoloClass.spinner_pre:     elem = C_PredSpinnerPre( cls, score, box )
					case E_YoloClass.slider:
						pts    = [ (float( x ), float( y )) for x, y in kpts_xy[ i ] ] if kpts_xy is not None else [ ]
						pconfs = [ float( c ) for c in kpts_conf[ i ] ] if kpts_conf is not None else [ 1.0 ] * len( pts )
						elem   = C_PredSlider( cls, score, box, pts, pconfs )

				elements.append( elem )

		return C_PredictedFrame( frame_index, w, h, infer_ms, elements )