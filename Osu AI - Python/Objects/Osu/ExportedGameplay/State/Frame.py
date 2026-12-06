from Utils.common_package_importer import *

from Objects.Osu.ExportedGameplay.State.Playfield import *
from Objects.Osu.ExportedGameplay.State.Cursor import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.BeatmapElement import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.Circle import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.Slider import *
from Objects.Osu.ExportedGameplay.State.BeatmapElement.Spinner import *



__all__ = [ 'T_Frame', 'C_Frame' ]

class T_Frame( TypedDict ):
	frame_index: Required[ int ]
	video_width: Required[ int ]
	video_height: Required[ int ]
	gameplay_time: Required[ float ]
	frame_stable_time: Required[ float ]
	rate: Required[ float ]
	playfield: Required[ T_Playfield ]
	cursor: Required[ T_Cursor ]
	objects: Required[ list[ T_BeatmapElement ] ]

class C_Frame:
	
	def __init__( self, raw_dict: T_Frame ):
		self.raw_dict = raw_dict
		self.c_playfield = C_Playfield( self.playfield )
		self.c_cursor = C_Cursor( self.cursor, self.c_playfield )
		self.c_objects: list[ C_BeatmapElement ] = [ ]
		for o in self.objects:
			c_object = None
			match o[ 'type' ]:
				case E_BeatmapElement_Type.circle: c_object = C_Circle( cast( T_Circle, o ) )
				case E_BeatmapElement_Type.slider: c_object = C_Slider( cast( T_Slider, o ) )
				case E_BeatmapElement_Type.spinner: c_object = C_Spinner( cast( T_Spinner, o ), self.c_playfield )
				case _: raise NotImplementedError
			assert c_object is not None
			self.c_objects.append( c_object )
	
	@property
	def physical_time( self ) -> float: return self.frame_stable_time
	
	@property
	def game_speed_rate( self ) -> float: return self.rate
	
	# region Dict Fields
	
	@property
	def frame_index( self ) -> int: return self.raw_dict[ 'frame_index' ]
	
	@property
	def video_width( self ) -> int: return self.raw_dict[ 'video_width' ]
	
	@property
	def video_height( self ) -> int: return self.raw_dict[ 'video_height' ]
	
	@property
	def gameplay_time( self ) -> float: return self.raw_dict[ 'gameplay_time' ]
	
	@property
	def frame_stable_time( self ) -> float: return self.raw_dict[ 'frame_stable_time' ]
	
	@property
	def rate( self ) -> float: return self.raw_dict[ 'rate' ]
	
	@property
	def playfield( self ) -> T_Playfield: return self.raw_dict[ 'playfield' ]
	
	@property
	def cursor( self ) -> T_Cursor: return self.raw_dict[ 'cursor' ]
	
	@property
	def objects( self ) -> list[ T_BeatmapElement ]: return self.raw_dict[ 'objects' ]
	
	# endregion Dict Fields
	
	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment