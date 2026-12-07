using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading.Tasks;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using osu.Framework.Allocation;
using osu.Framework.Graphics;
using osu.Framework.Platform;
using osu.Framework.Threading;
using osu.Framework.Timing;
using SixLabors.ImageSharp;
using SixLabors.ImageSharp.PixelFormats;

namespace osu.Game.Screens.Play {
    public partial class GameplayAgentController : Component {
        private readonly int port;
        private readonly Func<int, double, bool, Dictionary<string, object?>> stateCollector;
        private readonly Action<JObject> actionApplier;
        private readonly Action? onGameplayStarted;

        private readonly ManualClock manualClock = new ManualClock();

        [Resolved]
        private GameHost host { get; set; } = null!;

        [Resolved]
        private GameplayClockContainer gameplayClock { get; set; } = null!;

        [Resolved]
        private Player player { get; set; } = null!;

        private TcpListener? listener;
        private TcpClient? client;
        private NetworkStream? stream;

        private byte[]? pixelBuffer;
        private ScheduledDelegate? waitDrawDelegate;

        private int stepIndex;
        private bool nextCaptureImage = true;
        private bool nextIncludeObjects;
        private volatile bool stopped;

        public bool IsStopped => stopped;
        private volatile bool clientConnected;
        private volatile JObject? pendingAction;

        private ControllerState state = ControllerState.WaitStart;

        private enum ControllerState {
            WaitStart,
            WaitClient,
            WaitUpdate,
            ReadyToObserve,
            Exchanging,
        }

        public GameplayAgentController(
            int port,
            Func<int, double, bool, Dictionary<string, object?>> stateCollector,
            Action<JObject> actionApplier,
            Action? onGameplayStarted = null ) {
            this.port = port;
            this.stateCollector = stateCollector;
            this.actionApplier = actionApplier;
            this.onGameplayStarted = onGameplayStarted;
        }

        [BackgroundDependencyLoader]
        private void load() {
            gameplayClock.EnableDeterministicMode( manualClock );
        }

        protected override void Update() {
            base.Update();

            if ( stopped )
                return;

            switch ( state ) {
                case ControllerState.WaitStart:
                    if ( gameplayClock.IsRunning ) {
                        onGameplayStarted?.Invoke();
                        startListening();
                        state = ControllerState.WaitClient;
                    }

                    break;

                case ControllerState.WaitClient:
                    if ( clientConnected )
                        state = ControllerState.WaitUpdate;
                    break;

                case ControllerState.WaitUpdate:
                    state = ControllerState.ReadyToObserve;
                    break;

                case ControllerState.ReadyToObserve: {
                    var stateData = stateCollector( stepIndex, gameplayClock.CurrentTime, nextIncludeObjects );
                    pendingAction = null;
                    state = ControllerState.Exchanging;

                    if ( nextCaptureImage ) {
                        int framesWaited = 0;
                        waitDrawDelegate = host.DrawThread.Scheduler.AddDelayed( () => {
                            if ( stopped ) {
                                waitDrawDelegate?.Cancel();
                                return;
                            }

                            if ( ++framesWaited < 3 )
                                return;

                            waitDrawDelegate?.Cancel();

                            Task<Image<Rgba32>> screenshotTask = host.TakeScreenshotAsync();
                            Task.Run( () => exchangeStepAsync( stateData, screenshotTask ) );
                        }, 1, true );
                    }
                    else {
                        Task.Run( () => exchangeStepAsync( stateData, null ) );
                    }

                    break;
                }

                case ControllerState.Exchanging:
                    if ( pendingAction != null ) {
                        JObject action = pendingAction;
                        pendingAction = null;

                        string cmd = action[ "cmd" ]?.Value<string>() ?? "step";

                        if ( cmd == "restart" ) {
                            StopSession();
                            player.Restart( true );
                            return;
                        }

                        if ( cmd == "quit" ) {
                            StopSession();
                            return;
                        }

                        double dtMs = action[ "dt_ms" ]?.Value<double>() ?? ( 1000.0 / 60.0 );
                        nextCaptureImage = action[ "capture_image" ]?.Value<bool>() ?? nextCaptureImage;
                        nextIncludeObjects = action[ "include_objects" ]?.Value<bool>() ?? false;

                        actionApplier( action );
                        manualClock.CurrentTime += dtMs * manualClock.Rate;
                        stepIndex++;
                        state = ControllerState.WaitUpdate;
                    }

                    break;
            }
        }

        private void startListening() {
            listener = new TcpListener( IPAddress.Loopback, port );
            listener.Server.SetSocketOption( SocketOptionLevel.Socket, SocketOptionName.ReuseAddress, true );
            listener.Start();

            Task.Run( () =>
            {
                client = listener.AcceptTcpClient();
                client.NoDelay = true;
                stream = client.GetStream();
                clientConnected = true;
            } );
        }

        private async Task exchangeStepAsync( Dictionary<string, object?> stateData, Task<Image<Rgba32>>? screenshotTask ) {
            byte[] imgBytes = Array.Empty<byte>();
            int imgLength = 0;

            if ( screenshotTask != null ) {
                using ( Image<Rgba32> image = await screenshotTask.ConfigureAwait( false ) ) {
                    if ( stopped )
                        return;

                    stateData[ "image_width" ] = image.Width;
                    stateData[ "image_height" ] = image.Height;

                    imgLength = image.Width * image.Height * 4;
                    if ( pixelBuffer == null || pixelBuffer.Length != imgLength )
                        pixelBuffer = new byte[ imgLength ];

                    image.CopyPixelDataTo( pixelBuffer );
                    imgBytes = pixelBuffer;
                }
            }
            else {
                stateData[ "image_width" ] = 0;
                stateData[ "image_height" ] = 0;
            }

            if ( stopped || stream == null )
                return;

            byte[] jsonBytes = Encoding.UTF8.GetBytes( JsonConvert.SerializeObject( stateData ) );
            writePacket( stream, jsonBytes, imgBytes, imgLength );

            byte[] actionBytes = readPacket( stream );
            pendingAction = JObject.Parse( Encoding.UTF8.GetString( actionBytes ) );
        }

        private static void writePacket( NetworkStream s, byte[] jsonBytes, byte[] imgBytes, int imgLength ) {
            byte[] header = new byte[ 8 ];
            BinaryPrimitives.WriteInt32LittleEndian( header.AsSpan( 0, 4 ), jsonBytes.Length );
            BinaryPrimitives.WriteInt32LittleEndian( header.AsSpan( 4, 4 ), imgLength );

            s.Write( header, 0, 8 );
            s.Write( jsonBytes, 0, jsonBytes.Length );
            if ( imgLength > 0 )
                s.Write( imgBytes, 0, imgLength );
            s.Flush();
        }

        private static byte[] readPacket( NetworkStream s ) {
            byte[] lenBuf = new byte[ 4 ];
            readExact( s, lenBuf, 4 );
            int len = BinaryPrimitives.ReadInt32LittleEndian( lenBuf );

            byte[] payload = new byte[ len ];
            readExact( s, payload, len );
            return payload;
        }

        private static void readExact( NetworkStream s, byte[] buffer, int count ) {
            int offset = 0;
            while ( offset < count ) {
                int read = s.Read( buffer, offset, count - offset );
                if ( read == 0 )
                    break;

                offset += read;
            }
        }

        public void StopSession() {
            if ( stopped )
                return;

            stopped = true;
            waitDrawDelegate?.Cancel();
            stream?.Dispose();
            client?.Dispose();
            listener?.Stop();
        }

        protected override void Dispose( bool isDisposing ) {
            StopSession();
            base.Dispose( isDisposing );
        }
    }
}