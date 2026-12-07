using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using osu.Framework.Bindables;
using osu.Framework.Localisation;
using osu.Game.Configuration;
using osu.Game.Rulesets.Judgements;
using osu.Game.Rulesets.Mods;
using osu.Game.Rulesets.Objects;
using osu.Game.Rulesets.Objects.Drawables;
using osu.Game.Rulesets.Objects.Types;
using osu.Game.Rulesets.Osu.Objects;
using osu.Game.Rulesets.Osu.Objects.Drawables;
using osu.Game.Rulesets.Osu.Replays;
using osu.Game.Rulesets.Osu.UI;
using osu.Game.Rulesets.Scoring;
using osu.Game.Screens.Play;
using osuTK;

namespace osu.Game.Rulesets.Osu.Mods {
    public class OsuModAgent : Mod, IApplicableToPlayer {
        public override string Name => "AI Agent";
        public override string Acronym => "AGT";
        public override ModType Type => ModType.Automation;
        public override LocalisableString Description => "Allows an external AI agent to step and control gameplay over local TCP.";

        [SettingSource( "TCP Port", "Localhost TCP port for agent communication." )]
        public BindableInt Port { get; } = new BindableInt( 8765 ) {
            MinValue = 1024,
            MaxValue = 65535,
            Precision = 1,
        };

        private const float osurl_cursor_speed = 1200f;

        public void ApplyToPlayer( Player player ) {
            if ( player is ReplayPlayer ) return;

            var osuRuleset = ( DrawableOsuRuleset ) player.DrawableRuleset;
            var playfield = osuRuleset.Playfield;

            double lastObjectEndTime = osuRuleset.Beatmap.HitObjects.Max( h => h.GetEndTime() );

            var inputHandler = new OsuAgentInputHandler {
                GamefieldToScreenSpace = playfield.GamefieldToScreenSpace,
            };

            osuRuleset.KeyBindingInputManager.ReplayInputHandler = inputHandler;
            playfield.Cursor?.Show();

            var stepJudgements = new List<Dictionary<string, object?>>();
            var sliderTrackedMs = new Dictionary<Slider, double>();
            double lastStepTime = double.NaN;
            bool buttonHeld = false;

            osuRuleset.NewResult += r => {
                stepJudgements.Add( new Dictionary<string, object?> {
                    [ "type" ] = r.Type.ToString(),
                    [ "is_hit" ] = r.IsHit,
                    [ "time_offset" ] = r.TimeOffset,
                    [ "object_type" ] = r.HitObject.GetType().Name,
                } );
            };

            player.EnableAgentControl(
                Port.Value,
                ( stepIndex, gameplayTime, includeObjects ) => {
                    // 确保进入游玩后物理键鼠不会重新接管输入
                    osuRuleset.KeyBindingInputManager.UseParentInput = false;

                    double clockTime = osuRuleset.FrameStableClock.CurrentTime;
                    double dt = double.IsNaN( lastStepTime ) ? 0 : Math.Max( 0, clockTime - lastStepTime );
                    lastStepTime = clockTime;

                    foreach ( var slider in playfield.HitObjectContainer.AliveObjects.OfType<DrawableSlider>() ) {
                        if ( slider.Tracking.Value && clockTime >= slider.HitObject.StartTime && clockTime <= slider.HitObject.EndTime )
                            sliderTrackedMs[ slider.HitObject ] = sliderTrackedMs.GetValueOrDefault( slider.HitObject ) + dt;
                    }

                    var toScreen = playfield.GamefieldToScreenSpace;
                    var pfRect = playfield.HitObjectContainer.ScreenSpaceDrawQuad.AABBFloat;
                    float scaleToScreen = ( toScreen( new Vector2( 1, 0 ) ) - toScreen( Vector2.Zero ) ).Length;
                    Vector2 cursorScreen = toScreen( inputHandler.CursorGamefieldPosition );

                    var judgementsOut = stepJudgements.ToList();
                    stepJudgements.Clear();

                    float[] osurlObs = buildOsuRlObs( osuRuleset, inputHandler.CursorGamefieldPosition, buttonHeld, clockTime, sliderTrackedMs );

                    bool passedAndFinished = player.GameplayState.HasPassed
                                             && player.DimmableStoryboard.HasStoryboardEnded.Value
                                             && clockTime >= lastObjectEndTime + Player.RESULTS_DISPLAY_DELAY;

                    var data = new Dictionary<string, object?> {
                        [ "step_index" ] = stepIndex,
                        [ "gameplay_time" ] = gameplayTime,
                        [ "frame_stable_time" ] = clockTime,
                        [ "rate" ] = osuRuleset.FrameStableClock.Rate,
                        [ "done" ] = passedAndFinished || player.GameplayState.HasFailed,
                        [ "passed" ] = player.GameplayState.HasPassed,
                        [ "failed" ] = player.GameplayState.HasFailed,
                        [ "score" ] = new Dictionary<string, object?> {
                            [ "total_score" ] = player.ScoreProcessor.TotalScore.Value,
                            [ "accuracy" ] = player.ScoreProcessor.Accuracy.Value,
                            [ "combo" ] = player.ScoreProcessor.Combo.Value,
                            [ "max_combo" ] = player.ScoreProcessor.HighestCombo.Value,
                            [ "health" ] = player.HealthProcessor.Health.Value,
                        },
                        [ "judgements" ] = judgementsOut,
                        [ "playfield" ] = new Dictionary<string, object?> {
                            [ "rect_screen" ] = new[] { pfRect.X, pfRect.Y, pfRect.Width, pfRect.Height },
                            [ "scale_to_screen" ] = scaleToScreen,
                        },
                        [ "cursor" ] = new Dictionary<string, object?> {
                            [ "logic_pos" ] = new[] { inputHandler.CursorGamefieldPosition.X, inputHandler.CursorGamefieldPosition.Y },
                            [ "screen_pos" ] = new[] { cursorScreen.X, cursorScreen.Y },
                            [ "button_held" ] = buttonHeld,
                        },
                        [ "osurl_obs" ] = osurlObs,
                    };

                    return data;
                },
                action => {
                    double dtMs = action[ "dt_ms" ]?.Value<double>() ?? ( 1000.0 / 60.0 );
                    string mode = action[ "mode" ]?.Value<string>() ?? "relative";
                    float x = action[ "x" ]?.Value<float>() ?? 0f;
                    float y = action[ "y" ]?.Value<float>() ?? 0f;
                    buttonHeld = action[ "click" ]?.Value<bool>() ?? false;

                    Vector2 nextPos = mode == "absolute"
                        ? new Vector2( x, y )
                        : inputHandler.CursorGamefieldPosition + new Vector2( x, y ) * osurl_cursor_speed * ( float ) ( dtMs / 1000.0 );

                    inputHandler.CursorGamefieldPosition = Vector2.Clamp( nextPos, Vector2.Zero, OsuPlayfield.BASE_SIZE );
                    inputHandler.PressedActions = buttonHeld ? new List<OsuAction> { OsuAction.LeftButton } : new List<OsuAction>();
                },
                () => {
                    osuRuleset.KeyBindingInputManager.UseParentInput = false;
                    playfield.Cursor?.Show();
                }
            );
        }

        private static float[] buildOsuRlObs(
            DrawableOsuRuleset osuRuleset,
            Vector2 cursorLogic,
            bool buttonHeld,
            double clockTime,
            Dictionary<Slider, double> sliderTrackedMs ) {
            var alive = osuRuleset.Playfield.HitObjectContainer.AliveObjects.ToList();

            DrawableHitObject? activeHold = alive.FirstOrDefault( d =>
                ( d is DrawableSlider ds && !ds.Judged && ds.HeadCircle.IsHit && clockTime < ds.HitObject.EndTime )
                || ( d is DrawableSpinner dsp && !dsp.Judged && clockTime >= dsp.HitObject.StartTime && clockTime < dsp.HitObject.EndTime ) );

            DrawableHitObject? focusDrawable = null;

            if ( activeHold != null ) {
                focusDrawable = alive.FirstOrDefault( d => {
                    if ( d is DrawableHitCircle dc && !dc.Judged ) {
                        double diff = clockTime - dc.HitObject.StartTime;
                        return diff >= 0 && diff <= dc.HitObject.HitWindows.WindowFor( HitResult.Meh );
                    }

                    if ( d is DrawableSlider ds && !ds.HeadCircle.Judged ) {
                        double diff = clockTime - ds.HitObject.StartTime;
                        return diff >= 0 && diff <= ds.HeadCircle.HitObject.HitWindows.WindowFor( HitResult.Meh );
                    }

                    return false;
                } ) ?? activeHold;
            }
            else {
                focusDrawable = alive.FirstOrDefault( d => !d.Judged );
            }

            OsuHitObject? focusObj = focusDrawable?.HitObject as OsuHitObject
                                     ?? osuRuleset.Beatmap.HitObjects.FirstOrDefault( h => h.GetEndTime() >= clockTime );

            if ( focusObj == null )
                return new float[ 19 ];

            double duration = ( focusObj as IHasDuration )?.Duration ?? 0.0;
            double progress = duration > 0 ? Math.Clamp( ( clockTime - focusObj.StartTime ) / duration, 0, 1 ) : 0.0;

            Vector2 origin = focusObj.StackedPosition;
            Vector2 target = focusObj is Slider s ? s.StackedPosition + s.CurvePositionAt( progress ) : origin;

            float dx = target.X - cursorLogic.X;
            float dy = target.Y - cursorLogic.Y;
            float dist = MathF.Sqrt( dx * dx + dy * dy );
            float timeToTarget = ( float ) ( focusObj.StartTime - clockTime );

            float headHit = focusDrawable is DrawableSlider dSlider && dSlider.HeadCircle.IsHit ? 1f : 0f;
            float trackedRatio = focusObj is Slider sl && duration > 0
                ? ( float ) Math.Clamp( sliderTrackedMs.GetValueOrDefault( sl ) / duration, 0, 1 )
                : 0f;
            float rotTurns = focusDrawable is DrawableSpinner dSpinner ? dSpinner.Result.TotalRotation / 360f : 0f;

            float angle = MathF.Atan2( cursorLogic.Y - origin.Y, cursorLogic.X - origin.X );
            float radialDist = Vector2.Distance( cursorLogic, origin );
            Vector2 endDelta = focusObj is Slider slEnd ? slEnd.StackedEndPosition - origin : Vector2.Zero;
            float spans = focusObj is Slider slSpan ? slSpan.SpanCount() : 1f;

            return new[]
            {
                dx, dy, dist, timeToTarget, buttonHeld ? 1f : 0f,
                focusObj is HitCircle ? 1f : 0f,
                focusObj is Slider ? 1f : 0f,
                focusObj is Spinner ? 1f : 0f,
                (float)duration, (float)progress, headHit, trackedRatio, rotTurns,
                MathF.Sin(angle), MathF.Cos(angle), radialDist,
                endDelta.X, endDelta.Y, spans,
            };
        }
    }
}