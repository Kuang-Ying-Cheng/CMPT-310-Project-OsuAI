from Utils.common_package_importer import *

import cv2
import numpy as np

from Objects.Osu.ExportedGameplay.ExportedGameplay import *
from Objects.Osu.ExportedGameplay.State import *

__all__ = [ 'E_InspectorMode', 'C_ExportedGameplayInspector' ]


class E_InspectorMode( StrEnum ):
	Screen = 'Screen'
	Label  = 'Label'


class C_ExportedGameplayInspector:

	def __init__(
		self,
		gameplay: C_ExportedGameplay,
		mode: E_InspectorMode = E_InspectorMode.Screen,
		slider_keypoints: int = 9,
		follow_slider_direction: bool = False,
	):
		self.gameplay                = gameplay
		self.mode                    = mode
		self.slider_keypoints        = slider_keypoints
		self.follow_slider_direction = follow_slider_direction

	def render_frame( self, image: np.ndarray, frame: C_Frame ) -> np.ndarray:
		img = image.copy()

		self._draw_rect( img, frame.c_playfield, (100, 100, 100), 1 )

		for obj in frame.c_objects:
			match obj:
				case C_Circle():  self._draw_circle_obj( img, obj )
				case C_Slider():  self._draw_slider_obj( img, obj )
				case C_Spinner(): self._draw_spinner_obj( img, obj )

		self._draw_cursor( img, frame.c_cursor )
		self._draw_hud( img, frame )
		return img

	def show( self, start_index: int = 0 ):
		idx     = start_index
		playing = False
		total   = len( self.gameplay )
		delay   = max( 1, int( 1000 / self.gameplay.fps ) )
		title   = 'osu! Inspector (Space: Play/Pause, A/D: +-1, Z/C: +-10, M: Mode, Q: Quit)'

		while True:
			image, frame = self.gameplay[ idx ]
			vis          = self.render_frame( image, frame )
			cv2.imshow( title, vis )

			key = cv2.waitKey( delay if playing else 0 ) & 0xFF
			if key in (ord( 'q' ), 27):
				break
			elif key == ord( ' ' ):
				playing = not playing
			elif key == ord( 'm' ):
				self.mode = E_InspectorMode.Label if self.mode == E_InspectorMode.Screen else E_InspectorMode.Screen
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
			elif playing:
				idx = min( total - 1, idx + 1 )
				if idx == total - 1: playing = False

		cv2.destroyAllWindows()

	def export_video( self, output_path: str | Path ):
		fourcc = cv2.VideoWriter_fourcc( *'mp4v' )
		writer = cv2.VideoWriter( str( output_path ), fourcc, self.gameplay.fps, (self.gameplay.width, self.gameplay.height) )

		for image, frame in self.gameplay:
			print( f'Handling frame {frame.frame_index}/{self.gameplay.frame_count}...' )
			writer.write( self.render_frame( image, frame ) )

		writer.release()

	# region Drawing Helpers

	def _is_visible( self, elem: C_VisualElement ) -> bool:
		return elem.label_visible if self.mode == E_InspectorMode.Label else elem.screen_visible

	def _draw_circle_obj( self, img: np.ndarray, circle: C_Circle ):
		if self._is_visible( circle ):
			self._draw_rect( img, circle, (0, 255, 0), 2 )
			self._draw_circle( img, circle, (0, 200, 0), 1 )
			cv2.circle( img, self._pt( circle.screen_center_position ), 4, (0, 255, 0), -1 )

			x1, y1 = int( round( circle.screen_x ) ), int( round( circle.screen_y ) )
			cv2.putText( img, f'C {circle.state} a={circle.circle_alpha:.2f}', (x1, max( 15, y1 - 5 )), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 0), 1 )

		if self._is_visible( circle.c_approach_circle ):
			self._draw_circle( img, circle.c_approach_circle, (0, 255, 255), 1 )

	def _draw_slider_obj( self, img: np.ndarray, slider: C_Slider ):
		if self._is_visible( slider ):
			self._draw_rect( img, slider, (255, 165, 0), 2 )

			if slider.curve_screen and len( slider.curve_screen ) >= 2:
				pts = np.asarray( slider.curve_screen, dtype = np.float32 ).round().astype( np.int32 )
				cv2.polylines( img, [ pts ], False, (255, 200, 0), 2 )

				kps = slider.resample_curve( self.slider_keypoints, self.follow_slider_direction )
				for i, kp in enumerate( kps ):
					kx, ky = self._pt( kp )
					cv2.circle( img, (kx, ky), 4, (255, 255, 0), -1 )
					cv2.putText( img, str( i ), (kx + 4, ky - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 255, 255), 1 )

			x1, y1 = int( round( slider.screen_x ) ), int( round( slider.screen_y ) )
			tag    = f'S {slider.state} [{slider.snaked_start or 0.0:.2f},{slider.snaked_end or 0.0:.2f}] span={slider.current_span + 1}/{slider.span_count}'
			cv2.putText( img, tag, (x1, max( 15, y1 - 5 )), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 165, 0), 1 )

		# 滑条头及收缩圈
		if self._is_visible( slider.c_head ):
			if self.mode == E_InspectorMode.Label:
				self._draw_rect( img, slider.c_head, (0, 255, 0), 2 )
			cv2.circle( img, self._pt( slider.c_head.screen_center_position ), 5, (0, 255, 0), -1 )
		if self._is_visible( slider.c_head.c_approach_circle ):
			self._draw_circle( img, slider.c_head.c_approach_circle, (0, 255, 255), 1 )

		# 滑条尾
		if self._is_visible( slider.c_tail ):
			cv2.circle( img, self._pt( slider.c_tail.screen_center_position ), 5, (0, 0, 255), -1 )

		# 折返箭头
		for rep in slider.c_repeats:
			if not self._is_visible( rep ): continue
			self._draw_rect( img, rep, (255, 0, 255), 1 )
			rx, ry = self._pt( rep.screen_center_position )
			rad    = np.deg2rad( rep.rotation )
			ex, ey = int( round( rx + np.cos( rad ) * 20 ) ), int( round( ry + np.sin( rad ) * 20 ) )
			cv2.arrowedLine( img, (rx, ry), (ex, ey), (255, 0, 255), 2 )

		# 滑条豆
		for tick in slider.c_ticks:
			if not self._is_visible( tick ): continue
			self._draw_circle( img, tick, (255, 255, 255), -1 )

		# 滑条球与跟随圈
		if self._is_visible( slider.c_ball ):
			self._draw_circle( img, slider.c_ball, (0, 255, 255), 1 )
			cv2.circle( img, self._pt( slider.c_ball.screen_center_position ), 6, (0, 255, 255), -1 )

		if self._is_visible( slider.c_follow_circle ):
			self._draw_circle( img, slider.c_follow_circle, (0, 255, 255), 1 )

	def _draw_spinner_obj( self, img: np.ndarray, spinner: C_Spinner ):
		if not self._is_visible( spinner ): return

		color = (255, 128, 128) if spinner.is_pre else (255, 0, 0)
		name  = 'SpinnerPre' if spinner.is_pre else 'Spinner'

		self._draw_rect( img, spinner, color, 2 )
		self._draw_circle( img, spinner, color, 1 )
		sx, sy = self._pt( spinner.screen_center_position )
		cv2.drawMarker( img, (sx, sy), color, cv2.MARKER_CROSS, 30, 2 )
		cv2.putText( img, f'{name} {spinner.progress:.2f} {spinner.spm:.0f}spm s={spinner.disc_scale:.2f}', (sx + 10, sy - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1 )

	def _draw_cursor( self, img: np.ndarray, cursor: C_Cursor ):
		if not self._is_visible( cursor ): return

		if self.mode == E_InspectorMode.Label:
			self._draw_rect( img, cursor, (0, 0, 255), 2 )
		self._draw_circle( img, cursor, (0, 0, 255), 1 )
		cx, cy = self._pt( cursor.screen_center_position )
		cv2.drawMarker( img, (cx, cy), (0, 0, 255), cv2.MARKER_CROSS, 20, 2 )
		if cursor.actions:
			cv2.putText( img, '+'.join( sorted( cursor.actions ) ), (cx + 12, cy + 12), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 255), 1 )

	def _draw_hud( self, img: np.ndarray, frame: C_Frame ):
		hud = f'[{self.mode}] Frame: {frame.frame_index} | Time: {frame.frame_stable_time:.1f}ms | Rate: {frame.rate:.2f}x | Obj: {len( frame.c_objects )}'
		cv2.putText( img, hud, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2 )

	@staticmethod
	def _draw_rect( img: np.ndarray, elem: C_VisualElement, color: tuple[ int, int, int ], thickness: int ):
		x1, y1, x2, y2 = (int( round( v ) ) for v in elem.screen_box)
		cv2.rectangle( img, (x1, y1), (x2, y2), color, thickness )

	@staticmethod
	def _draw_circle( img: np.ndarray, elem: C_VisualCircle, color: tuple[ int, int, int ], thickness: int ):
		cx, cy = int( round( elem.screen_center_x ) ), int( round( elem.screen_center_y ) )
		r      = max( 1, int( round( elem.radius ) ) )
		cv2.circle( img, (cx, cy), r, color, thickness )

	@staticmethod
	def _pt( pos: tuple[ float, float ] ) -> tuple[ int, int ]:
		return int( round( pos[ 0 ] ) ), int( round( pos[ 1 ] ) )

	# endregion Drawing Helpers

	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment