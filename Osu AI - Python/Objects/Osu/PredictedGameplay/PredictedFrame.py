from Utils.common_package_importer import *

from Objects.Osu.PredictedGameplay.PredictedElement import *

__all__ = [ 'C_PredictedFrame' ]


class C_PredictedFrame:

	def __init__(
		self,
		frame_index: int,
		image_width: int,
		image_height: int,
		infer_ms: float,
		elements: list[ 'C_PredictedElement' ],
	):
		self.frame_index  = frame_index
		self.image_width  = image_width
		self.image_height = image_height
		self.infer_ms     = infer_ms
		self.elements     = elements

		self.cursors: list[ C_PredCursor ]                 = [ ]
		self.circles: list[ C_PredCircle ]                 = [ ]
		self.approach_circles: list[ C_PredApproachCircle ] = [ ]
		self.sliders: list[ C_PredSlider ]                 = [ ]
		self.slider_balls: list[ C_PredSliderBall ]        = [ ]
		self.reverse_arrows: list[ C_PredReverseArrow ]    = [ ]
		self.spinners: list[ C_PredSpinner ]               = [ ]
		self.spinner_pres: list[ C_PredSpinnerPre ]        = [ ]

		for elem in elements:
			match elem:
				case C_PredCursor():         self.cursors.append( elem )
				case C_PredCircle():         self.circles.append( elem )
				case C_PredApproachCircle(): self.approach_circles.append( elem )
				case C_PredSlider():         self.sliders.append( elem )
				case C_PredSliderBall():     self.slider_balls.append( elem )
				case C_PredReverseArrow():   self.reverse_arrows.append( elem )
				case C_PredSpinner():        self.spinners.append( elem )
				case C_PredSpinnerPre():     self.spinner_pres.append( elem )

	@property
	def cursor( self ) -> 'C_PredCursor | None':
		return max( self.cursors, key = lambda c: c.conf ) if self.cursors else None

	# region Magic Methods

	def __len__( self ) -> int: return len( self.elements )

	def __iter__( self ) -> Iterator[ 'C_PredictedElement' ]: return iter( self.elements )

	# endregion Magic Methods

	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment