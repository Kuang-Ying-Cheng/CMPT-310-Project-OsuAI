from Utils.common_package_importer import *

__all__ = [ 'C_VisualElement', 'C_VisualRectangle', 'C_VisualCircle' ]


class C_VisualElement( ABC ):

	@property
	def screen_visible( self ) -> bool: return True

	@property
	def label_visible( self ) -> bool: return False

	@property
	@abstractmethod
	def screen_x( self ) -> float: ...

	@property
	@abstractmethod
	def screen_y( self ) -> float: ...

	@property
	def screen_position( self ) -> tuple[ float, float ]: return self.screen_x, self.screen_y

	@property
	def screen_center_x( self ) -> float: return self.screen_x + self.screen_width / 2

	@property
	def screen_center_y( self ) -> float: return self.screen_y + self.screen_height / 2

	@property
	def screen_center_position( self ) -> tuple[ float, float ]: return self.screen_center_x, self.screen_center_y

	@property
	@abstractmethod
	def screen_width( self ) -> float: ...

	@property
	@abstractmethod
	def screen_height( self ) -> float: ...

	@property
	def screen_box( self ) -> tuple[ float, float, float, float ]: return self.screen_x, self.screen_y, self.screen_x + self.screen_width, self.screen_y + self.screen_height

	def to_yolo_bbox( self, image_width: float, image_height: float ) -> tuple[ float, float, float, float ] | None:
		x1, y1, x2, y2 = self.screen_box
		x1             = max( 0.0, min( x1, image_width ) )
		y1             = max( 0.0, min( y1, image_height ) )
		x2             = max( 0.0, min( x2, image_width ) )
		y2             = max( 0.0, min( y2, image_height ) )
		w              = x2 - x1
		h              = y2 - y1
		if w < 2.0 or h < 2.0: return None
		return (x1 + x2) * 0.5 / image_width, (y1 + y2) * 0.5 / image_height, w / image_width, h / image_height

	def to_yolo_label( self, class_id: int, image_width: float, image_height: float ) -> str | None:
		bbox = self.to_yolo_bbox( image_width, image_height )
		if bbox is None: return None
		xc, yc, w, h = bbox
		return f'{class_id} {xc:.6f} {yc:.6f} {w:.6f} {h:.6f}'

	def to_yolo_pose_label(
		self,
		class_id: int,
		image_width: float,
		image_height: float,
		num_keypoints: int,
		keypoints: list[ tuple[ float, float ] ] | None = None,
	) -> str | None:
		bbox = self.to_yolo_bbox( image_width, image_height )
		if bbox is None: return None
		xc, yc, w, h = bbox
		parts        = [ f'{class_id}', f'{xc:.6f}', f'{yc:.6f}', f'{w:.6f}', f'{h:.6f}' ]

		if keypoints is None:
			parts.extend( [ '0 0 0' ] * num_keypoints )
		else:
			for kx, ky in keypoints:
				nx = max( 0.0, min( kx / image_width, 1.0 ) )
				ny = max( 0.0, min( ky / image_height, 1.0 ) )
				v  = 2 if (0.0 <= kx <= image_width and 0.0 <= ky <= image_height) else 1
				parts.append( f'{nx:.6f} {ny:.6f} {v}' )

		return ' '.join( parts )


class C_VisualRectangle( C_VisualElement, ABC ): ...


class C_VisualCircle( C_VisualElement, ABC ):

	@property
	def radius( self ) -> float: return self.screen_width / 2
