from Utils.common_package_importer import *



__all__ = [ 'E_BeatmapElement_Type', 'E_BeatmapElement_State', 'T_BeatmapElement', 'C_BeatmapElement' ]

class E_BeatmapElement_Type( StrEnum ):
	circle = 'circle'
	slider = 'slider'
	spinner = 'spinner'

class E_BeatmapElement_State( StrEnum ):
	Idle = 'Idle'
	Hit = 'Hit'
	Miss = 'Miss'

class T_BeatmapElement( TypedDict ):
	id: Required[ int ]
	combo_index: Required[ int ]
	index_in_combo: Required[ int ]
	type: Required[ E_BeatmapElement_Type ]
	start_time: Required[ float ]
	end_time: Required[ float ]
	alpha: Required[ float ]
	radius_gamefield: Required[ float ]
	radius_screen: Required[ float ]
	center_screen: Required[ tuple[ float, float ] ]
	is_present: Required[ bool ]
	judged: Required[ bool ]
	is_hit: Required[ bool ]
	state: Required[ E_BeatmapElement_State ]

class C_BeatmapElement( ABC ):
	
	def __init__( self, raw_dict: T_BeatmapElement ): self._raw_dict = raw_dict
	
	# region Dict Fields
	
	@property
	@abstractmethod
	def raw_dict( self ): ...
	
	@property
	def id( self ) -> int: return self._raw_dict[ 'id' ]
	
	@property
	def combo_index( self ) -> int: return self._raw_dict[ 'combo_index' ]
	
	@property
	def index_in_combo( self ) -> int: return self._raw_dict[ 'index_in_combo' ]
	
	@property
	def type( self ) -> E_BeatmapElement_Type: return self._raw_dict[ 'type' ]
	
	@property
	def start_time( self ) -> float: return self._raw_dict[ 'start_time' ]
	
	@property
	def end_time( self ) -> float: return self._raw_dict[ 'end_time' ]
	
	@property
	def alpha( self ) -> float: return self._raw_dict[ 'alpha' ]
	
	@property
	def radius_gamefield( self ) -> float: return self._raw_dict[ 'radius_gamefield' ]
	
	@property
	def radius_screen( self ) -> float: return self._raw_dict[ 'radius_screen' ]
	
	@property
	def center_screen( self ) -> tuple[ float, float ]: return self._raw_dict[ 'center_screen' ]
	
	@property
	def is_present( self ) -> bool: return self._raw_dict[ 'is_present' ]
	
	@property
	def judged( self ) -> bool: return self._raw_dict[ 'judged' ]
	
	@property
	def is_hit( self ) -> bool: return self._raw_dict[ 'is_hit' ]
	
	@property
	def state( self ) -> E_BeatmapElement_State: return self._raw_dict[ 'state' ]
	
	# endregion Dict Fields
	
	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment