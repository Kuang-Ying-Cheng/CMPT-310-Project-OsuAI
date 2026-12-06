from Utils.common_package_importer import *

import subprocess
import cv2
import numpy as np

from Objects.Osu.PredictedGameplay import *
from Objects.YOLO.YoloDatasetExporter import E_YoloClass
from Objects.YOLO.YoloVideoInspector import C_YoloVideoInspector

__all__ = [ 'C_YoloLiveRecorder' ]


class C_YoloLiveRecorder:

	def __init__( self, output_path: str | Path, fps: float = 60.0 ):
		self.output_path = Path( output_path )
		self.fps         = fps
		self._proc: subprocess.Popen | None = None
		self._frame_size: tuple[ int, int ] | None = None

	def render(
		self,
		image: np.ndarray,
		pred: C_PredictedFrame,
		tracker: C_GameplayTracker | None = None,
		state: dict | None = None,
		action: np.ndarray | None = None,
	) -> np.ndarray:
		img = image.copy()

		# 1. YOLO 原始检测框与滑条骨架
		for elem in pred.elements:
			x1, y1, x2, y2 = (int( round( v ) ) for v in elem.screen_box)
			color          = C_YoloVideoInspector.CLASS_COLORS[ elem.cls ]
			cx, cy         = int( round( elem.screen_center_x ) ), int( round( elem.screen_center_y ) )

			cv2.rectangle( img, (x1, y1), (x2, y2), color, 2 )
			cv2.putText( img, f'{elem.cls.name} {elem.conf:.2f}', (x1, max( 15, y1 - 5 )), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1 )

			if isinstance( elem, C_PredSlider ) and elem.keypoints:
				self._draw_slider_keypoints( img, elem.keypoints )
			elif elem.cls in (E_YoloClass.spinner, E_YoloClass.spinner_pre, E_YoloClass.cursor):
				cv2.drawMarker( img, (cx, cy), color, cv2.MARKER_CROSS, 20, 2 )
			else:
				cv2.circle( img, (cx, cy), 4, color, -1 )

		# 2. 追踪器焦点与瞄准方向叠加
		focus_tag = 'NONE'
		if tracker is not None and tracker.playfield_rect is not None and tracker.focus is not None:
			focus      = tracker.focus
			fx, fy     = self._pt( tracker.to_screen( focus.current_target_pos ) )
			cx, cy     = self._pt( tracker.to_screen( tracker.cursor_logic ) )
			t_rem      = focus.start_time - tracker.current_time

			extra = ''
			if isinstance( focus, C_TrackedSlider ):
				extra = f' hit={int( focus.head_hit )} p={focus.ball_progress:.2f}'
			elif isinstance( focus, C_TrackedSpinner ):
				extra = f' exp={int( focus.is_expanded )}'

			focus_tag = f'{focus.kind}#{focus.track_id}{extra} t={t_rem:+.0f}ms'
			cv2.circle( img, (fx, fy), 16, (255, 255, 255), 2 )
			cv2.arrowedLine( img, (cx, cy), (fx, fy), (0, 255, 180), 2, tipLength = 0.25 )
			cv2.putText( img, f'FOCUS {focus_tag}', (fx + 18, max( 18, fy - 8 )), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2 )

		# 3. 顶部 HUD（状态 / 决策 / 判定）
		hud1 = f'Frame: {pred.frame_index} | Det: {len( pred )} | Infer: {pred.infer_ms:.1f}ms'
		if state is not None:
			sc   = state[ 'score' ]
			hud1 = f"Step: {state[ 'step_index' ]} | t={state[ 'frame_stable_time' ]:.0f}ms | C={sc[ 'combo' ]} Acc={sc[ 'accuracy' ] * 100:.1f}% | Det={len( pred )}"
		cv2.putText( img, hud1, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2 )

		hud2_parts = [ ]
		if tracker is not None:
			hud2_parts.append( f'Preempt={tracker.estimated_preempt_ms:.0f}ms' )
		if action is not None:
			hud2_parts.append( f'Move=({action[ 0 ]:+.2f},{action[ 1 ]:+.2f}) Click={int( action[ 2 ] > 0.5 )}' )
		hud2_parts.append( f'Focus={focus_tag}' )
		cv2.putText( img, ' | '.join( hud2_parts ), (10, 48), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (200, 255, 200), 1 )

		if state is not None and state.get( 'judgements' ):
			jdg = ', '.join( f"{j[ 'type' ]}({j[ 'object_type' ]}, {j[ 'time_offset' ]:+.0f}ms)" for j in state[ 'judgements' ] )
			cv2.putText( img, f'JDG: {jdg}', (10, 72), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2 )

		return img

	def write(
		self,
		image: np.ndarray,
		pred: C_PredictedFrame,
		tracker: C_GameplayTracker | None = None,
		state: dict | None = None,
		action: np.ndarray | None = None,
	) -> np.ndarray:
		vis = self.render( image, pred, tracker, state, action )

		if self._proc is None:
			h, w             = vis.shape[ :2 ]
			self._frame_size = (w, h)
			self._start_ffmpeg( w, h )

		self._proc.stdin.write( vis.tobytes() )
		return vis

	def close( self ):
		if self._proc is not None:
			self._proc.stdin.close()
			self._proc.wait()
			self._proc = None
			print( f'Saved live prediction video to: {self.output_path.resolve()}' )

	def _start_ffmpeg( self, width: int, height: int ):
		self.output_path.parent.mkdir( parents = True, exist_ok = True )
		cmd = [
			'ffmpeg', '-y',
			'-f', 'rawvideo',
			'-pixel_format', 'bgr24',
			'-video_size', f'{width}x{height}',
			'-framerate', str( self.fps ),
			'-i', 'pipe:0',
			'-c:v', 'libx264',
			'-preset', 'fast',
			'-bf', '0',
			'-pix_fmt', 'yuv420p',
			'-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2',
			str( self.output_path ),
		]
		self._proc = subprocess.Popen( cmd, stdin = subprocess.PIPE )

	# region Drawing Helpers

	@staticmethod
	def _draw_slider_keypoints( img: np.ndarray, keypoints: list[ tuple[ float, float ] ] ):
		pts = np.asarray( keypoints, dtype = np.float32 ).round().astype( np.int32 )
		if len( pts ) >= 2:
			cv2.polylines( img, [ pts ], False, (255, 200, 0), 2 )

		for i, (kx, ky) in enumerate( pts ):
			cv2.circle( img, (int( kx ), int( ky )), 4, (255, 255, 0), -1 )
			cv2.putText( img, str( i ), (int( kx ) + 4, int( ky ) - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 255, 255), 1 )

	@staticmethod
	def _pt( pos: tuple[ float, float ] ) -> tuple[ int, int ]:
		return int( round( pos[ 0 ] ) ), int( round( pos[ 1 ] ) )

	# endregion Drawing Helpers

	# region Magic Methods

	def __enter__( self ) -> 'C_YoloLiveRecorder': return self

	def __exit__( self, exc_type, exc_val, exc_tb ): self.close()

	# endregion Magic Methods

	def _format_dummy_( self ): ...  # At end of class to correct PyCharm auto tab of above region comment