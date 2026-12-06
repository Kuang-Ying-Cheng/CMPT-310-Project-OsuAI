using System.Collections.Generic;
using osu.Framework.Input.StateChanges;
using osu.Game.Input.Handlers;
using osuTK;

namespace osu.Game.Rulesets.Osu.Replays {
    public class OsuAgentInputHandler : ReplayInputHandler {
        public Vector2 CursorGamefieldPosition { get; set; } = new Vector2( 256, 192 );

        public List<OsuAction> PressedActions { get; set; } = new List<OsuAction>();

        public override bool IsActive => true;

        public override double? SetFrameFromTime( double time ) => time;

        public override void CollectPendingInputs( List<IInput> inputs ) {
            base.CollectPendingInputs( inputs );

            inputs.Add( new MousePositionAbsoluteInput { Position = GamefieldToScreenSpace( CursorGamefieldPosition ) } );
            inputs.Add( new ReplayState<OsuAction> { PressedActions = new List<OsuAction>( PressedActions ) } );
        }
    }
}