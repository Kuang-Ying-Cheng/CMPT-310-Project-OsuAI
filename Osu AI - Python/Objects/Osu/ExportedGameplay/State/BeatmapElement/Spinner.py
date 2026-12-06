from Utils.common_package_importer import *

from Objects.Osu.ExportedGameplay.State.VisualElement import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.BeatmapElement import *

if TYPE_CHECKING:
	from Objects.Osu.ExportedGameplay.State.Playfield import C_Playfield

__all__ = [ 'T_Spinner', 'C_Spinner' ]


class T_Spinner( T_BeatmapElement ):
	spm: Required[ float ]
	is_spinning: Required[ bool ]
	total_rotation: Required[ float ]
	progress: Required[ float ]
	disc_scale: Required[ float ]


class C_Spinner( C_BeatmapElement, C_VisualCircle ):

	def __init__( self, raw_dict: T_Spinner, playfield: 'C_Playfield' ):
		super().__init__( raw_dict )
		self._base_radius = playfield.screen_height / 2

	@property
	def is_pre( self ) -> bool: return 0.05 <= self.disc_scale <= 0.25

	@property
	def is_expanded( self ) -> bool: return self.disc_scale >= 0.25

	# region Dict Fields

	@property
	def raw_dict( self ) -> T_Spinner: return cast( T_Spinner, self._raw_dict )

	@property
	def spm( self ) -> float: return self.raw_dict[ 'spm' ]

	@property
	def is_spinning( self ) -> bool: return self.raw_dict[ 'is_spinning' ]

	@property
	def total_rotation( self ) -> float: return self.raw_dict[ 'total_rotation' ]

	@property
	def progress( self ) -> float: return self.raw_dict[ 'progress' ]

	@property
	def disc_scale( self ) -> float: return self.raw_dict[ 'disc_scale' ]

	# endregion Dict Fields

	# region C_VisualCircle

	@property
	def screen_visible( self ): return self.alpha > 0 and self.disc_scale > 0

	@property
	def label_visible( self ): return self.state == E_BeatmapElement_State.Idle and self.alpha > 0.10 and (self.is_pre or self.is_expanded)

	@property
	def screen_x( self ): return self.screen_center_x - self.radius

	@property
	def screen_y( self ): return self.screen_center_y - self.radius

	@property
	def screen_width( self ): return self.radius * 2

	@property
	def screen_height( self ): return self.radius * 2

	@property
	def screen_center_x( self ): return self.screen_center_position[ 0 ]

	@property
	def screen_center_y( self ): return self.screen_center_position[ 1 ]

	@property
	def screen_center_position( self ): return self.center_screen

	@property
	def radius( self ): return self._base_radius * self.disc_scale

	# endregion C_VisualCircle

	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment
