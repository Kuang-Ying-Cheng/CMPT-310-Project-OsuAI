from Utils.common_package_importer import *

import shutil
import random

from Objects import *


def video_inspect( target, manual_inspect = True, export_file = False ):
	video_path = exported_gameplay_path / target
	out_path   = inspected_gameplay_path / target

	with C_ExportedGameplay( video_path ) as gameplay:
		inspector = C_ExportedGameplayInspector( gameplay, slider_keypoints = 9 )
		if manual_inspect: inspector.show()
		if export_file: inspector.export_video( out_path )


def data_labeling( frame_stride = 10, gameplay_count = 99999, remove_old = True ):
	if remove_old and yolo_dataset_path.is_dir():
		shutil.rmtree( yolo_dataset_path )
		print( f'Removed Old Data: {yolo_dataset_path}' )

	data_list = list( exported_gameplay_path.rglob( '*.mp4' ) )
	data_list = random.sample( data_list, k = min( len( data_list ), gameplay_count ) )

	exporter = C_YoloDatasetExporter(
		yolo_dataset_path,
		frame_stride = frame_stride,
		val_ratio = 0.2,
		seed = 42,
		class_strides = {
			E_YoloClass.spinner_pre  : 2,
			E_YoloClass.spinner      : 3,
			E_YoloClass.reverse_arrow: 3,
		},
	)

	for data_path in data_list:
		print( f'Labeling: {data_path}' )
		with C_ExportedGameplay( data_path ) as gameplay: exporter.add_gameplay( gameplay )

	yaml_path = exporter.write_yaml()


def train( epochs: int, remove_old = True ):
	from ultralytics import YOLO

	if remove_old and yolo_project_path.is_dir():
		shutil.rmtree( yolo_project_path )
		print( f'Removed Old Model: {yolo_project_path}' )

	model = YOLO( yolo_model_path / 'yolo26n-pose.pt' )
	model.train(
		data = yolo_dataset_path / 'dataset.yaml',
		epochs = epochs,
		patience = 25,
		imgsz = 640,
		batch = 64,  # 24GB 显存直接吃满 nbs=64
		device = 0,
		workers = 4,  # Windows 建议 4；Linux 可改 8
		cache = 'ram',  # 内存充裕时大幅加速（内存紧张改 False）
		amp = True,  # 若出现 NaN loss 或 mAP=0，改为 False
		compile = False,
		cos_lr = True,
		close_mosaic = 15,
		hsv_h = 0.05,  # 增强不同谱面 Combo 配色泛化
		degrees = 0.0,
		flipud = 0.0,
		fliplr = 0.0,
		erasing = 0.1,  # 降低随机擦除，避免抹掉 cursor / reverse_arrow
		project = 'Temp',
		name = yolo_project_name,
	)

	for project in Path( './runs/pose/Temp' ).iterdir(): shutil.move( project, yolo_train_path )
	shutil.rmtree( './runs' )


def model_inspect( target, manual_inspect = True, export_file = False ):
	weights_path = yolo_project_path / 'weights/best.pt'
	video_path   = exported_gameplay_path / target
	out_path     = predicted_gameplay_path / target

	print( f'Writing: {out_path}...' )

	with C_ExportedGameplayVideo( video_path ) as video:
		inspector = C_YoloVideoInspector( video, weights_path, imgsz = 640, conf = 0.5 )
		if manual_inspect: inspector.show()
		if export_file: inspector.export_video( out_path )


def state_tracker_test( target, print_interval = 10 ):
	predictor = C_YoloPredictor( yolo_project_path / 'weights/best.pt', imgsz = 640, conf = 0.5 )
	with C_ExportedGameplay( exported_gameplay_path / target ) as gameplay:
		tracker = C_GameplayTracker( playfield_rect = gameplay.c_state[ 0 ].c_playfield.rect_screen )
		dt_ms   = 1000.0 / gameplay.fps

		for idx, (image, gt_frame) in enumerate( gameplay ):
			pred  = predictor.predict_frame( image, idx )
			held  = bool( gt_frame.c_cursor.actions )
			focus = tracker.update( pred, dt_ms, button_held = held )
			obs   = tracker.to_osurl_obs( normalized = True )  # 直接喂给 osuRL PPO: model.predict( obs )

			if focus is not None and idx % print_interval == 0:
				print( f'Frame {idx} | Preempt={tracker.estimated_preempt_ms:.0f}ms | Focus={focus.kind}#{focus.track_id} t_rem={obs[ 3 ] * 1000:.0f}ms' )


def gameplay_test( model: str | None, use_vision: bool, port: int, print_interval = 10 ):
	dt_ms     = 1000.0 / 60.0
	prev_time = None
	predictor = C_YoloPredictor( yolo_project_path / 'weights/best.pt', imgsz = 640, conf = 0.5 ) if use_vision else None
	recorder  = C_YoloLiveRecorder( predicted_gameplay_path / 'live_test.mp4', fps = 1000.0 / dt_ms ) if use_vision else None
	tracker   = C_GameplayTracker()

	if model is None:
		player = C_ScriptedPolicy()
	else:
		from stable_baselines3 import PPO

		player = PPO.load( model, device = 'cpu' )

	with C_OsuClientBridge( port = port ) as bridge:
		try:
			while True:
				state, image = bridge.recv_observation()
				if state is None: break
				if state[ 'done' ]:
					sc = state[ 'score' ]
					print( f"Finished! Score={sc[ 'total_score' ]} Acc={sc[ 'accuracy' ] * 100:.2f}% MaxCombo={sc[ 'max_combo' ]}" )
					bridge.send_quit()
					break

				cur_time  = state[ 'frame_stable_time' ]
				real_dt   = 0.0 if prev_time is None else max( 0.0, cur_time - prev_time )
				prev_time = cur_time

				if use_vision:
					if tracker.playfield_rect is None:
						tracker.reset( tuple( state[ 'playfield' ][ 'rect_screen' ] ) )
					pred = predictor.predict_frame( image, state[ 'step_index' ] )
					tracker.update( pred, real_dt, button_held = state[ 'cursor' ][ 'button_held' ] )
					obs = tracker.to_osurl_obs( normalized = True )
				else:
					obs = bridge.get_normalized_osurl_obs( state )

				action = player.predict( obs, dt_ms = dt_ms, normalized = True ) if model is None else player.predict( obs, deterministic = True )[ 0 ]

				if recorder is not None: recorder.write( image, pred, tracker, state, action )

				if state[ 'step_index' ] % print_interval == 0 or state[ 'judgements' ]:
					gt_obs = bridge.get_normalized_osurl_obs( state ) if use_vision else None
					bridge.print_step_info( state, obs, action, normalized = True, gt_obs = gt_obs )

				bridge.send_step(
					x = action[ 0 ],
					y = action[ 1 ],
					click = action[ 2 ] > 0.5,
					dt_ms = dt_ms,
					mode = 'relative',
					capture_image = use_vision,
				)
		finally:
			if recorder is not None:
				recorder.close()


if __name__ == '__main__':
	osu_resource_path       = Path( r'./Resources/Osu' )
	exported_gameplay_path  = osu_resource_path / 'Gameplay/Exported'
	inspected_gameplay_path = osu_resource_path / 'Gameplay/Inspected'
	predicted_gameplay_path = osu_resource_path / 'Gameplay/Predicted'
	aiplayer_gameplay_path = osu_resource_path / 'Gameplay/AI Player'

	yolo_project_name  = '2026.12.6'
	yolo_resource_path = Path( r'./Resources/YOLO' )
	yolo_model_path    = yolo_resource_path / 'Models'
	yolo_dataset_path  = yolo_resource_path / 'Datasets' / yolo_project_name
	yolo_train_path    = yolo_resource_path / 'Training'
	yolo_project_path  = yolo_train_path / yolo_project_name

	inspect_mode   = False
	inspect_target = r"Border Line/[Border Line] [Easy] [Autoplay].mp4"
	port           = 8765
	print_interval = 10
	player_model   = r'../osuRL-main/runs/bladee_path_tracking_v1/model.zip'
	vision_mode    = True

	# video_inspect( target = inspect_target, manual_inspect = inspect_mode, export_file = not inspect_mode )
	# data_labeling( frame_stride = 10, gameplay_count = 100 )
	# train( epochs = 100 )
	# model_inspect( target = inspect_target, manual_inspect = inspect_mode, export_file = not inspect_mode )
	# state_tracker_test( target = inspect_target, print_interval = print_interval )
	# gameplay_test( model = None, use_vision = vision_mode, port = port, print_interval = print_interval )
	gameplay_test( model = player_model, use_vision = vision_mode, port = port, print_interval = print_interval )

	exit()
