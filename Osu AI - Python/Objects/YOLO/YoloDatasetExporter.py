from Utils.common_package_importer import *

import random
import cv2

from Objects.Osu.ExportedGameplay.ExportedGameplay import *
from Objects.Osu.ExportedGameplay.State import *

__all__ = [ 'E_YoloClass', 'C_YoloDatasetExporter' ]


class E_YoloClass( IntEnum ):
	cursor          = 0
	circle          = 1
	approach_circle = 2
	slider          = 3
	slider_ball     = 4
	reverse_arrow   = 5
	spinner         = 6
	spinner_pre     = 7


class C_YoloDatasetExporter:

	def __init__(
		self,
		output_dir: str | Path,
		frame_stride: int = 1,
		val_ratio: float = 0.2,
		seed: int | None = None,
		include_empty: bool = False,
		slider_keypoints: int = 9,
		class_strides: dict[ E_YoloClass, int ] | None = None,
	):
		self.output_dir       = Path( output_dir )
		self.frame_stride     = frame_stride
		self.val_ratio        = val_ratio
		self.include_empty    = include_empty
		self.slider_keypoints = slider_keypoints
		self.class_strides    = class_strides or { }
		self._rng             = random.Random( seed )

		for split in ('train', 'val'):
			(self.output_dir / 'images' / split).mkdir( parents = True, exist_ok = True )
			(self.output_dir / 'labels' / split).mkdir( parents = True, exist_ok = True )

	def add_gameplay( self, gameplay: C_ExportedGameplay, prefix: str | None = None ):
		prefix = prefix or gameplay.video_path.stem
		w, h   = gameplay.width, gameplay.height

		for idx in range( len( gameplay ) ):
			frame           = gameplay.c_state[ idx ]
			labels, classes = self._extract_labels( frame, w, h )
			if not labels and not self.include_empty: continue

			if frame.c_cursor.label_visible:
				cursor_label = frame.c_cursor.to_yolo_pose_label( E_YoloClass.cursor, w, h, self.slider_keypoints )
				if cursor_label is not None:
					labels.append( cursor_label )
					classes.add( E_YoloClass.cursor )

			stride = min( (self.class_strides.get( c, self.frame_stride ) for c in classes), default = self.frame_stride )
			if idx % stride != 0: continue

			image = gameplay.c_video[ idx ]
			split = 'val' if self._rng.random() < self.val_ratio else 'train'
			stem  = f'{prefix}_{idx:06d}'

			cv2.imwrite( str( self.output_dir / 'images' / split / f'{stem}.jpg' ), image )
			(self.output_dir / 'labels' / split / f'{stem}.txt').write_text( '\n'.join( labels ), encoding = 'utf-8' )

	def write_yaml( self ) -> Path:
		names_block = '\n'.join( f'  {cls.value}: {cls.name}' for cls in E_YoloClass )
		flip_idx    = list( range( self.slider_keypoints ) )
		content     = (
			f'path: {self.output_dir.resolve().as_posix()}\n'
			f'train: images/train\n'
			f'val: images/val\n\n'
			f'kpt_shape: [{self.slider_keypoints}, 3]\n'
			f'flip_idx: {flip_idx}\n\n'
			f'names:\n'
			f'{names_block}\n'
		)
		yaml_path   = self.output_dir / 'dataset.yaml'
		yaml_path.write_text( content, encoding = 'utf-8' )
		return yaml_path

	def _extract_labels( self, frame: C_Frame, width: float, height: float ) -> tuple[ list[ str ], set[ E_YoloClass ] ]:
		labels: list[ str ]         = [ ]
		classes: set[ E_YoloClass ] = set()
		k                           = self.slider_keypoints

		def append_label( cls: E_YoloClass, label: str | None ):
			if label is not None:
				labels.append( label )
				classes.add( cls )

		for obj in frame.c_objects:
			match obj:
				case C_Circle():
					if obj.label_visible:
						append_label( E_YoloClass.circle, obj.to_yolo_pose_label( E_YoloClass.circle, width, height, k ) )
					if obj.c_approach_circle.label_visible:
						append_label( E_YoloClass.approach_circle, obj.c_approach_circle.to_yolo_pose_label( E_YoloClass.approach_circle, width, height, k ) )

				case C_Slider():
					if obj.label_visible:
						kps = obj.resample_curve( k )
						append_label( E_YoloClass.slider, obj.to_yolo_pose_label( E_YoloClass.slider, width, height, k, kps ) )

					head = obj.c_head
					if head.label_visible:
						append_label( E_YoloClass.circle, head.to_yolo_pose_label( E_YoloClass.circle, width, height, k ) )
					if head.c_approach_circle.label_visible:
						append_label( E_YoloClass.approach_circle, head.c_approach_circle.to_yolo_pose_label( E_YoloClass.approach_circle, width, height, k ) )

					if obj.c_ball.label_visible:
						append_label( E_YoloClass.slider_ball, obj.c_ball.to_yolo_pose_label( E_YoloClass.slider_ball, width, height, k ) )

					for rep in obj.c_repeats:
						if rep.label_visible:
							append_label( E_YoloClass.reverse_arrow, rep.to_yolo_pose_label( E_YoloClass.reverse_arrow, width, height, k ) )

				case C_Spinner():
					if obj.label_visible:
						cls = E_YoloClass.spinner_pre if obj.is_pre else E_YoloClass.spinner
						append_label( cls, obj.to_yolo_pose_label( cls, width, height, k ) )

		return labels, classes
