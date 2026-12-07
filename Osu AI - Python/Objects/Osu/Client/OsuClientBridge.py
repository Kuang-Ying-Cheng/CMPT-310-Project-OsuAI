from Utils.common_package_importer import *

import json
import socket
import struct
import cv2
import numpy as np

from Objects.Osu.PredictedGameplay.GameplayTracker import OSURL_OBS_SCALE

__all__ = [ 'C_OsuClientBridge' ]


class C_OsuClientBridge:

	def __init__( self, host: str = '127.0.0.1', port: int = 27182 ):
		self.host = host
		self.port = port
		self._sock: socket.socket | None = None

	def connect( self ):
		self._sock = socket.create_connection( (self.host, self.port) )
		self._sock.setsockopt( socket.IPPROTO_TCP, socket.TCP_NODELAY, 1 )

	def recv_observation( self ) -> tuple[ dict | None, np.ndarray | None ]:
		header = self._recv_exact( 8 )
		if header is None: return None, None

		json_len, img_len  = struct.unpack( '<II', header )
		raw_json           = self._recv_exact( json_len )
		if raw_json is None: return None, None

		state                    = json.loads( raw_json.decode( 'utf-8' ) )
		image: np.ndarray | None = None

		if img_len > 0:
			raw_img = self._recv_exact( img_len )
			if raw_img is None: return None, None
			w, h  = state[ 'image_width' ], state[ 'image_height' ]
			rgba  = np.frombuffer( raw_img, dtype = np.uint8 ).reshape( (h, w, 4) )
			image = cv2.cvtColor( rgba, cv2.COLOR_RGBA2BGR )

		return state, image

	def send_step(
		self,
		x: float,
		y: float,
		click: bool,
		dt_ms: float = 1000.0 / 60.0,
		mode: Literal[ 'relative', 'absolute' ] = 'relative',
		capture_image: bool = True,
		include_objects: bool = False,
	):
		self._send_json( {
			'cmd'            : 'step',
			'dt_ms'          : dt_ms,
			'mode'           : mode,
			'x'              : float( x ),
			'y'              : float( y ),
			'click'          : bool( click ),
			'capture_image'  : bool( capture_image ),
			'include_objects': bool( include_objects ),
		} )

	def send_restart( self ): self._send_json( { 'cmd': 'restart' } )

	def send_quit( self ): self._send_json( { 'cmd': 'quit' } )

	@staticmethod
	def get_normalized_osurl_obs( state: dict ) -> np.ndarray:
		return np.asarray( state[ 'osurl_obs' ], dtype = np.float32 ) / OSURL_OBS_SCALE

	def close( self ):
		if self._sock is not None:
			self._sock.close()
			self._sock = None

	def _send_json( self, payload: dict ):
		data = json.dumps( payload ).encode( 'utf-8' )
		self._sock.sendall( struct.pack( '<I', len( data ) ) + data )

	def _recv_exact( self, n: int ) -> bytes | None:
		buf = bytearray( n )
		mv  = memoryview( buf )
		pos = 0
		while pos < n:
			r = self._sock.recv_into( mv[ pos: ] )
			if r == 0: return None
			pos += r
		return bytes( buf )

	@staticmethod
	def format_osurl_obs( obs: np.ndarray, normalized: bool = True ) -> str:
		raw = obs * OSURL_OBS_SCALE if normalized else obs
		if raw[ 5 ] > 0.5:
			kind = 'circle '
		elif raw[ 6 ] > 0.5:
			kind = 'slider '
		elif raw[ 7 ] > 0.5:
			kind = 'spinner'
		else:
			return 'NONE   | (no active target)'

		base = f'{kind} | d=({raw[ 0 ]:+6.1f},{raw[ 1 ]:+6.1f}) dist={raw[ 2 ]:5.1f} | t_rem={raw[ 3 ]:+6.0f}ms | held={int( raw[ 4 ] > 0.5 )}'

		if raw[ 6 ] > 0.5:
			base += f' | head={int( raw[ 10 ] > 0.5 )} prog={raw[ 9 ]:.2f} dur={raw[ 8 ]:.0f}ms trk={raw[ 11 ]:.2f} spans={raw[ 18 ]:.0f} end=({raw[ 16 ]:+.0f},{raw[ 17 ]:+.0f})'
		elif raw[ 7 ] > 0.5:
			base += f' | prog={raw[ 9 ]:.2f} dur={raw[ 8 ]:.0f}ms turns={raw[ 12 ]:+.2f} rad={raw[ 15 ]:.1f}'

		return base

	@classmethod
	def print_step_info(
		cls,
		state: dict,
		obs: np.ndarray,
		action: np.ndarray,
		normalized: bool = True,
		gt_obs: np.ndarray | None = None,
	):
		sc     = state[ 'score' ]
		cx, cy = state[ 'cursor' ][ 'logic_pos' ]
		click  = action[ 2 ] > 0.5

		print(
			f"[Step {state[ 'step_index' ]:05d} | t={state[ 'frame_stable_time' ]:8.1f}ms | "
			f"Combo={sc[ 'combo' ]:3d} Acc={sc[ 'accuracy' ] * 100:5.1f}% HP={sc[ 'health' ]:.2f}]"
		)
		print( f"  IN : {cls.format_osurl_obs( obs, normalized )}" )
		if gt_obs is not None:
			print( f"  GT : {cls.format_osurl_obs( gt_obs, normalized )}" )
		print( f"  OUT: move=({action[ 0 ]:+5.2f},{action[ 1 ]:+5.2f}) click={action[ 2 ]:.2f}({int( click )}) | cur=({cx:5.1f},{cy:5.1f})" )

		if state[ 'judgements' ]:
			judgs = ', '.join( f"{j[ 'type' ]}({j[ 'object_type' ]}, {j[ 'time_offset' ]:+.1f}ms)" for j in state[ 'judgements' ] )
			print( f"  JDG: {judgs}" )

	# region Magic Methods

	def __enter__( self ) -> 'C_OsuClientBridge':
		self.connect()
		return self

	def __exit__( self, exc_type, exc_val, exc_tb ): self.close()

	# endregion Magic Methods

	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment