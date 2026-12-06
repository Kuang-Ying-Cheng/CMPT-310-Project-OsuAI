// Copyright (c) ppy Pty Ltd <contact@ppy.sh>. Licensed under the MIT Licence.
// See the LICENCE file in the repository root for full licence text.

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using Newtonsoft.Json;
using osu.Framework.Allocation;
using osu.Framework.Graphics;
using osu.Framework.Platform;
using osu.Framework.Threading;
using osu.Framework.Timing;
using SixLabors.ImageSharp;
using SixLabors.ImageSharp.PixelFormats;

namespace osu.Game.Screens.Play
{
    public partial class GameplayVideoRecorder : Component
    {
        private const int draw_frames_to_wait = 3;

        private readonly int fps;
        private readonly double frameStepMs;
        private readonly string? outputDirectory;
        private readonly Func<int, double, Dictionary<string, object?>?>? stateCollector;
        private readonly ManualClock manualClock = new ManualClock();

        private GameplayClockContainer gameplayClock = null!;

        [Resolved]
        private GameHost host { get; set; } = null!;

        [Resolved]
        private Storage storage { get; set; } = null!;

        private Process? ffmpegProcess;
        private StreamWriter? stateWriter;
        private byte[]? pixelBuffer;
        private ScheduledDelegate? waitDrawDelegate;

        private RecorderState state = RecorderState.WaitStart;
        private volatile bool captureCompleted;
        private bool stopped;
        private int frameIndex;
        private Dictionary<string, object?>? pendingFrameState;

        private string videoOutputPath = null!;
        private string stateOutputPath = null!;

        public GameplayVideoRecorder(int fps = 100, string? outputDirectory = null, Func<int, double, Dictionary<string, object?>?>? stateCollector = null)
        {
            this.fps = fps;
            this.outputDirectory = outputDirectory;
            this.stateCollector = stateCollector;
            frameStepMs = 1000.0 / fps;
        }

        [BackgroundDependencyLoader]
        private void load(GameplayClockContainer gameplayClock)
        {
            this.gameplayClock = gameplayClock;
            gameplayClock.EnableDeterministicMode(manualClock);

            string dir = outputDirectory ?? storage.GetFullPath("videos", createIfNotExisting: true);
            Directory.CreateDirectory(dir);

            string baseName = $"osu_{DateTime.Now:yyyy-MM-dd_HH-mm-ss}";
            videoOutputPath = Path.Combine(dir, $"{baseName}.mp4");
            stateOutputPath = Path.Combine(dir, $"{baseName}.jsonl");

            if ( stateCollector != null )
                stateWriter = new StreamWriter(stateOutputPath, false, new UTF8Encoding(false));
        }

        protected override void Update()
        {
            base.Update();

            if ( stopped )
                return;

            switch ( state )
            {
                case RecorderState.WaitStart:
                    if ( gameplayClock.IsRunning )
                        state = RecorderState.WaitUpdate;
                    break;

                case RecorderState.Step:
                    manualClock.CurrentTime += frameStepMs * manualClock.Rate;
                    state = RecorderState.WaitUpdate;
                    break;

                case RecorderState.WaitUpdate:
                    state = RecorderState.ReadyToCapture;
                    break;

                case RecorderState.ReadyToCapture:
                    pendingFrameState = stateCollector?.Invoke(frameIndex, gameplayClock.CurrentTime);
                    captureCompleted = false;
                    state = RecorderState.Capturing;

                    int framesWaited = 0;
                    waitDrawDelegate = host.DrawThread.Scheduler.AddDelayed(() =>
                    {
                        if ( stopped )
                        {
                            waitDrawDelegate?.Cancel();
                            return;
                        }

                        if ( ++framesWaited < draw_frames_to_wait )
                            return;

                        waitDrawDelegate?.Cancel();
                        Task<Image<Rgba32>> screenshotTask = host.TakeScreenshotAsync();
                        Task.Run(() => processCapturedFrameAsync(screenshotTask));
                    }, 1, true);
                    break;

                case RecorderState.Capturing:
                    if ( captureCompleted )
                    {
                        frameIndex++;
                        state = RecorderState.Step;
                    }

                    break;
            }
        }

        private async Task processCapturedFrameAsync(Task<Image<Rgba32>> screenshotTask)
        {
            using ( Image<Rgba32> image = await screenshotTask.ConfigureAwait(false) )
            {
                if ( stopped )
                    return;

                if ( ffmpegProcess == null )
                    startFfmpeg(image.Width, image.Height);

                int requiredBytes = image.Width * image.Height * 4;
                if ( pixelBuffer == null || pixelBuffer.Length != requiredBytes )
                    pixelBuffer = new byte[ requiredBytes ];

                image.CopyPixelDataTo(pixelBuffer);
                ffmpegProcess!.StandardInput.BaseStream.Write(pixelBuffer, 0, requiredBytes);

                if ( stateWriter != null && pendingFrameState != null )
                {
                    pendingFrameState[ "video_width" ] = image.Width;
                    pendingFrameState[ "video_height" ] = image.Height;
                    stateWriter.WriteLine(JsonConvert.SerializeObject(pendingFrameState));
                    pendingFrameState = null;
                }
            }

            captureCompleted = true;
        }

        private void startFfmpeg(int width, int height)
        {
            ffmpegProcess = new Process
            {
                StartInfo = new ProcessStartInfo
                {
                    FileName = "ffmpeg",
                    Arguments = $"-y -f rawvideo -pixel_format rgba -video_size {width}x{height} -framerate {fps} -i pipe:0 -c:v libx264 -preset fast -bf 0 -pix_fmt yuv420p -vf \"scale=trunc(iw/2)*2:trunc(ih/2)*2\" \"{videoOutputPath}\"",
                    UseShellExecute = false,
                    RedirectStandardInput = true,
                    CreateNoWindow = true,
                }
            };

            ffmpegProcess.Start();
        }

        public void StopRecording()
        {
            if ( stopped )
                return;

            stopped = true;
            waitDrawDelegate?.Cancel();

            if ( ffmpegProcess != null )
            {
                ffmpegProcess.StandardInput.Close();
                ffmpegProcess.WaitForExit();
                ffmpegProcess.Dispose();
                ffmpegProcess = null;
            }

            if ( stateWriter != null )
            {
                stateWriter.Flush();
                stateWriter.Dispose();
                stateWriter = null;
            }
        }

        protected override void Dispose(bool isDisposing)
        {
            StopRecording();
            base.Dispose(isDisposing);
        }

        private enum RecorderState
        {
            WaitStart,
            Step,
            WaitUpdate,
            ReadyToCapture,
            Capturing
        }
    }
}
