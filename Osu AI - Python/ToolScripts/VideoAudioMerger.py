from Utils.common_package_importer import *

import subprocess

from Objects.Osu.ExportedGameplay.ExportedGameplayVideo import *
from Objects.Osu.ExportedGameplay.State.ExportedGameplayState import *

__all__ = [ 'calc_audio_offset_by_jsonl', 'mux_audio_at_offset', 'mux_audio_by_jsonl' ]


def calc_audio_offset_by_jsonl(
	state_path: str | Path,
	ref_video_path: str | Path | None = None,
) -> tuple[ float, float, float ]:
	"""根据 jsonl 及与其配对的原视频，计算音频嵌入时间偏移（秒）、游戏倍速与原视频帧率。"""
	state_path     = Path( state_path )
	ref_video_path = Path( ref_video_path ) if ref_video_path is not None else state_path.with_suffix( '.mp4' )
	state          = C_ExportedGameplayState( state_path )

	mid  = len( state ) // 2
	ref  = state[ mid ]
	rate = ref.rate

	if ref_video_path.is_file():
		with C_ExportedGameplayVideo( ref_video_path ) as ref_video:
			ref_fps = ref_video.fps
	else:
		dt_ms   = state[ mid + 1 ].gameplay_time - ref.gameplay_time
		ref_fps = 1000.0 * rate / dt_ms

	t_video    = ref.frame_index / ref_fps
	t_audio    = ref.gameplay_time / 1000.0
	offset_sec = t_video - t_audio / rate
	return offset_sec, rate, ref_fps


def mux_audio_at_offset(
	video_path: str | Path,
	audio_path: str | Path,
	output_path: str | Path,
	offset_sec: float,
	rate: float = 1.0,
):
	"""在指定时间偏移（秒）处将音频嵌入目标视频。"""
	video_path  = Path( video_path )
	audio_path  = Path( audio_path )
	output_path = Path( output_path )
	output_path.parent.mkdir( parents = True, exist_ok = True )

	with C_ExportedGameplayVideo( video_path ) as video:
		target_fps = video.fps

	embed_frame = offset_sec * target_fps

	af: list[ str ] = [ ]
	if abs( rate - 1.0 ) > 1e-3:
		af.append( f'atempo={rate:.6f}' )

	if offset_sec >= 0:
		delay_ms = int( round( offset_sec * 1000.0 ) )
		if delay_ms > 0:
			af.append( f'adelay={delay_ms}:all=1' )
		audio_input = [ '-i', str( audio_path ) ]
	else:
		audio_input = [ '-ss', f'{-offset_sec * rate:.6f}', '-i', str( audio_path ) ]

	cmd = [ 'ffmpeg', '-y', '-i', str( video_path ), *audio_input, '-c:v', 'copy', '-c:a', 'aac' ]
	if af:
		cmd += [ '-af', ','.join( af ) ]
	cmd += [ '-map', '0:v:0', '-map', '1:a:0', '-shortest', str( output_path ) ]

	print( f'Muxing (target_fps={target_fps:.2f}, rate={rate:.2f}, offset={offset_sec:+.3f}s, frame={embed_frame:+.1f}) -> {output_path.resolve()}' )
	subprocess.run( cmd, check = True )


def mux_audio_by_jsonl(
	video_path: str | Path,
	audio_path: str | Path,
	output_path: str | Path,
	state_path: str | Path | None = None,
	ref_video_path: str | Path | None = None,
):
	video_path = Path( video_path )
	state_path = Path( state_path ) if state_path is not None else video_path.with_suffix( '.jsonl' )

	offset_sec, rate, ref_fps = calc_audio_offset_by_jsonl( state_path, ref_video_path )
	with C_ExportedGameplayVideo( video_path ) as target_video:
		target_fps = target_video.fps

	ref_frame    = offset_sec * ref_fps
	target_frame = ref_frame * (target_fps / ref_fps)
	target_sec   = target_frame / target_fps

	print( f'Offset from jsonl: ref_fps={ref_fps:.2f} (frame={ref_frame:+.1f}) -> target_fps={target_fps:.2f} (frame={target_frame:+.1f}, {target_sec:+.3f}s)' )
	mux_audio_at_offset( video_path, audio_path, output_path, target_sec, rate )


if __name__ == '__main__':
	osu_resource_path      = Path( r'../Resources/Osu' )
	beatmap_path           = osu_resource_path / 'Beatmaps'
	aiplayer_gameplay_path = osu_resource_path / 'Gameplay/AI Player'

	output_path = aiplayer_gameplay_path / r'Internet Survivor - Ayaponzu feat. beatMARIO - ZixkyST - Easy - Visual State - 2026-12-06_23-00_merged.mp4'
	video_path  = aiplayer_gameplay_path / r'Internet Survivor - Ayaponzu feat. beatMARIO - ZixkyST - Easy - Visual State - 2026-12-06_23-00.mp4'
	state_path  = aiplayer_gameplay_path / r'Internet Survivor - Ayaponzu feat. beatMARIO - ZixkyST - Easy - Exact State - 2026-12-06_21-18-46.jsonl'
	audio_path  = beatmap_path / r'1912962 Ayaponzu_ feat. beatMARIO - INTERNET SURVIVOR\audio.mp3'

	offset_sec, rate, ref_fps = calc_audio_offset_by_jsonl( state_path )
	mux_audio_at_offset( video_path, audio_path, output_path, offset_sec, rate )