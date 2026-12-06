from Utils.common_package_importer import *

from Objects.Osu.ExportedGameplay.State.VisualElement import *

if TYPE_CHECKING:
	from Objects.YOLO.YoloDatasetExporter import E_YoloClass

__all__ = [
	'C_PredictedElement',
	'C_PredictedCircle',
	'C_PredCursor',
	'C_PredCircle',
	'C_PredApproachCircle',
	'C_PredSlider',
	'C_PredSliderBall',
	'C_PredReverseArrow',
	'C_PredSpinner',
	'C_PredSpinnerPre',
]


class C_PredictedElement( C_VisualElement ):

	def __init__( self, cls: 'E_YoloClass', conf: float, box: tuple[ float, float, float, float ] ):
		self.cls  = cls
		self.conf = conf
		self._box = box

	# region C_VisualElement

	@property
	def screen_x( self ) -> float: return self._box[ 0 ]

	@property
	def screen_y( self ) -> float: return self._box[ 1 ]

	@property
	def screen_width( self ) -> float: return self._box[ 2 ] - self._box[ 0 ]

	@property
	def screen_height( self ) -> float: return self._box[ 3 ] - self._box[ 1 ]

	@property
	def screen_box( self ) -> tuple[ float, float, float, float ]: return self._box

	# endregion C_VisualElement

	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment


class C_PredictedCircle( C_PredictedElement, C_VisualCircle ):

	@property
	def radius( self ) -> float: return max( self.screen_width, self.screen_height ) * 0.5


class C_PredCursor( C_PredictedCircle ): ...


class C_PredCircle( C_PredictedCircle ): ...


class C_PredApproachCircle( C_PredictedCircle ): ...


class C_PredSliderBall( C_PredictedCircle ): ...


class C_PredSpinner( C_PredictedCircle ): ...


class C_PredSpinnerPre( C_PredictedCircle ): ...


class C_PredReverseArrow( C_PredictedElement, C_VisualRectangle ): ...


class C_PredSlider( C_PredictedElement, C_VisualRectangle ):

	def __init__(
		self,
		cls: 'E_YoloClass',
		conf: float,
		box: tuple[ float, float, float, float ],
		keypoints: list[ tuple[ float, float ] ],
		keypoint_confs: list[ float ],
	):
		super().__init__( cls, conf, box )
		self.keypoints      = keypoints
		self.keypoint_confs = keypoint_confs

	@property
	def head_pos( self ) -> tuple[ float, float ]: return self.keypoints[ 0 ]

	@property
	def tail_pos( self ) -> tuple[ float, float ]: return self.keypoints[ -1 ]
