from Utils.common_package_importer import *

import math
import numpy as np

from Objects.Osu.PredictedGameplay.GameplayTracker import OSURL_OBS_SCALE

__all__ = [ 'C_ScriptedPolicy' ]


class C_ScriptedPolicy:

	def __init__(
		self,
		cursor_speed: float = 1200.0,
		hit_radius: float = 36.0,
		spin_radius: float = 45.0,
		spin_rps: float = 4.0,
	):
		self.cursor_speed = cursor_speed
		self.hit_radius   = hit_radius
		self.spin_radius  = spin_radius
		self.spin_rps     = spin_rps

	def predict( self, obs: np.ndarray, dt_ms: float = 1000.0 / 60.0, normalized: bool = True ) -> np.ndarray:
		raw = obs * OSURL_OBS_SCALE if normalized else obs

		dx, dy      = float( raw[ 0 ] ), float( raw[ 1 ] )
		t_rem       = float( raw[ 3 ] )
		button_held = raw[ 4 ] > 0.5
		is_circle   = raw[ 5 ] > 0.5
		is_slider   = raw[ 6 ] > 0.5
		is_spinner  = raw[ 7 ] > 0.5
		head_hit    = raw[ 10 ] > 0.5

		if not (is_circle or is_slider or is_spinner):
			return np.array( [ 0.0, 0.0, 0.0 ], dtype = np.float32 )

		max_step = self.cursor_speed * (dt_ms / 1000.0)

		if is_spinner:
			angle      = math.atan2( float( raw[ 13 ] ), float( raw[ 14 ] ) )
			if t_rem <= dt_ms:
				angle += 2.0 * math.pi * self.spin_rps * (dt_ms / 1000.0)
			move_dx    = dx + self.spin_radius * math.cos( angle )
			move_dy    = dy + self.spin_radius * math.sin( angle )
			mx         = float( np.clip( move_dx / max_step, -1.0, 1.0 ) )
			my         = float( np.clip( move_dy / max_step, -1.0, 1.0 ) )
			click      = 1.0 if t_rem <= dt_ms else 0.0
			return np.array( [ mx, my, click ], dtype = np.float32 )

		mx       = float( np.clip( dx / max_step, -1.0, 1.0 ) )
		my       = float( np.clip( dy / max_step, -1.0, 1.0 ) )
		rem_dist = math.hypot( dx - mx * max_step, dy - my * max_step )

		if is_slider and head_hit:
			click = 1.0
		else:
			click = 1.0 if (t_rem <= dt_ms * 0.5 and rem_dist <= self.hit_radius and not button_held) else 0.0

		return np.array( [ mx, my, click ], dtype = np.float32 )