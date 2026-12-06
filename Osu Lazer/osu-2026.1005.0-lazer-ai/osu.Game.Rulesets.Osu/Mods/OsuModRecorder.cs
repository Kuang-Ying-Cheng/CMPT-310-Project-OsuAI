// Copyright (c) ppy Pty Ltd <contact@ppy.sh>. Licensed under the MIT Licence.
// See the LICENCE file in the repository root for full licence text.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.CompilerServices;
using osu.Framework.Bindables;
using osu.Framework.Localisation;
using osu.Game.Configuration;
using osu.Game.Rulesets.Mods;
using osu.Game.Rulesets.Objects;
using osu.Game.Rulesets.Objects.Types;
using osu.Game.Rulesets.Osu.Objects;
using osu.Game.Rulesets.Osu.Objects.Drawables;
using osu.Game.Rulesets.Osu.UI;
using osu.Game.Rulesets.Osu.UI.Cursor;
using osu.Game.Screens.Play;
using osu.Game.Rulesets.Osu.Skinning.Argon;
using osuTK;

namespace osu.Game.Rulesets.Osu.Mods
{
    public class OsuModRecorder : Mod, IApplicableToPlayer
    {
        public override string Name => "Video Recorder";
        public override string Acronym => "REC";
        public override ModType Type => ModType.Automation;
        public override LocalisableString Description => "Records gameplay frame-by-frame to a local video via FFmpeg.";

        [SettingSource("Target FPS", "The frame rate of the recorded video.")]
        public BindableInt TargetFps { get; } = new BindableInt(100)
        {
            MinValue = 1,
            MaxValue = 240,
            Precision = 1,
        };

        [SettingSource("Export Frame State", "Exports per-frame object and cursor states to a .jsonl file.")]
        public BindableBool ExportState { get; } = new BindableBool(true);

        public void ApplyToPlayer(Player player)
        {
            player.EnableVideoRecording(
                TargetFps.Value,
                stateCollector: ExportState.Value ? (frameIndex, time) => collectFrameState(player, frameIndex, time) : null
            );
        }

        private static Dictionary<string, object?> collectFrameState(Player player, int frameIndex, double gameplayTime)
        {
            var osuRuleset = ( DrawableOsuRuleset )player.DrawableRuleset;
            OsuPlayfield playfield = osuRuleset.Playfield;

            Func<Vector2, Vector2> toScreen = playfield.GamefieldToScreenSpace;
            Func<Vector2, Vector2> toGamefield = playfield.ScreenSpaceToGamefield;

            float scaleToScreen = ( toScreen(new Vector2(1, 0)) - toScreen(Vector2.Zero) ).Length;
            double frameStableTime = osuRuleset.FrameStableClock.CurrentTime;

            var playfieldRect = playfield.HitObjectContainer.ScreenSpaceDrawQuad.AABBFloat;

            var cursorContainer = playfield.Cursor as OsuCursorContainer;
            OsuCursor? cursor = cursorContainer?.ActiveCursor;
            Vector2 cursorScreenPos = cursor?.ScreenSpaceDrawQuad.Centre ?? Vector2.Zero;
            Vector2 cursorGamefieldPos = toGamefield(cursorScreenPos);

            var objects = new List<Dictionary<string, object?>>();

            foreach ( var dho in playfield.HitObjectContainer.AliveObjects )
            {
                var osuObj = ( OsuHitObject )dho.HitObject;

                var objData = new Dictionary<string, object?>
                {
                    [ "id" ] = RuntimeHelpers.GetHashCode(osuObj),
                    [ "start_time" ] = osuObj.StartTime,
                    [ "end_time" ] = osuObj.GetEndTime(),
                    [ "alpha" ] = dho.Alpha,
                    [ "is_present" ] = dho.IsPresent,
                    [ "state" ] = dho.State.Value.ToString(),
                    [ "judged" ] = dho.Judged,
                    [ "is_hit" ] = dho.IsHit,
                    [ "combo_index" ] = osuObj.ComboIndex,
                    [ "index_in_combo" ] = osuObj.IndexInCurrentCombo,
                    [ "radius_gamefield" ] = osuObj.Radius,
                    [ "radius_screen" ] = osuObj.Radius * scaleToScreen,
                };

                switch ( dho )
                {
                    case DrawableHitCircle circle:
                    {
                        Vector2 centerScreen = toScreen(circle.HitObject.StackedPosition);
                        var hitRect = circle.HitArea.ScreenSpaceDrawQuad.AABBFloat;

                        objData[ "type" ] = "circle";
                        objData[ "center_gamefield" ] = pt(circle.HitObject.StackedPosition);
                        objData[ "center_screen" ] = pt(centerScreen);
                        objData[ "bbox_screen" ] = new[] { hitRect.X, hitRect.Y, hitRect.Width, hitRect.Height };
                        objData[ "circle_alpha" ] = circle.CirclePiece.Alpha;
                        objData[ "approach_alpha" ] = circle.ApproachCircle.Alpha;
                        objData[ "approach_scale" ] = circle.ApproachCircle.Scale.X;
                        objData[ "time_preempt" ] = circle.HitObject.TimePreempt;
                        break;
                    }

                    case DrawableSlider slider:
                    {
                        double completionProgress = Math.Clamp(( frameStableTime - slider.HitObject.StartTime ) / slider.HitObject.Duration, 0, 1);
                        var sliderBody = slider.SliderBody;
                        var bodyRect = slider.Body.ScreenSpaceDrawQuad.AABBFloat;

                        var curveScreen = sliderBody?.CurrentCurve
                                                    .Select(p => pt(toScreen(slider.HitObject.StackedPosition + p)))
                                                    .ToList();

                        Vector2 ballGamefield = slider.HitObject.StackedPosition + slider.HitObject.CurvePositionAt(completionProgress);
                        Vector2 ballScreen = toScreen(ballGamefield);

                        var repeats = new List<Dictionary<string, object?>>();
                        var ticks = new List<Dictionary<string, object?>>();

                        foreach ( var nested in slider.NestedHitObjects )
                        {
                            switch ( nested )
                            {
                                case DrawableSliderRepeat repeat:
                                    repeats.Add(new Dictionary<string, object?>
                                    {
                                        [ "repeat_index" ] = repeat.HitObject.RepeatIndex,
                                        [ "center_screen" ] = pt(repeat.ScreenSpaceDrawQuad.Centre),
                                        [ "alpha" ] = repeat.Alpha,
                                        [ "arrow_alpha" ] = repeat.Arrow.Alpha,
                                        [ "is_present" ] = repeat.IsPresent,
                                        [ "rotation" ] = repeat.Arrow.Rotation,
                                        [ "judged" ] = repeat.Judged,
                                        [ "is_hit" ] = repeat.IsHit,
                                    });
                                    break;

                                case DrawableSliderTick tick:
                                    ticks.Add(new Dictionary<string, object?>
                                    {
                                        [ "start_time" ] = tick.HitObject.StartTime,
                                        [ "center_screen" ] = pt(toScreen(tick.HitObject.Position + tick.HitObject.StackOffset)),
                                        [ "alpha" ] = tick.Alpha,
                                        [ "is_present" ] = tick.IsPresent,
                                        [ "judged" ] = tick.Judged,
                                        [ "is_hit" ] = tick.IsHit,
                                    });
                                    break;
                            }
                        }

                        objData[ "type" ] = "slider";
                        objData[ "center_gamefield" ] = pt(slider.HitObject.StackedPosition);
                        objData[ "center_screen" ] = pt(toScreen(slider.HitObject.StackedPosition));
                        objData[ "end_screen" ] = pt(toScreen(slider.HitObject.StackedEndPosition));
                        objData[ "body_quad_screen" ] = new[] { bodyRect.X, bodyRect.Y, bodyRect.Width, bodyRect.Height };
                        objData[ "body_alpha" ] = slider.Body.Alpha;
                        objData[ "completion_progress" ] = completionProgress;
                        objData[ "repeat_count" ] = slider.HitObject.RepeatCount;
                        objData[ "span_count" ] = slider.HitObject.SpanCount();
                        objData[ "current_span" ] = slider.HitObject.SpanAt(completionProgress);
                        objData[ "span_progress" ] = slider.HitObject.ProgressAt(completionProgress);
                        objData[ "snaked_start" ] = sliderBody?.SnakedStart;
                        objData[ "snaked_end" ] = sliderBody?.SnakedEnd;
                        objData[ "curve_screen" ] = curveScreen;
                        objData[ "tracking" ] = slider.Tracking.Value;
                        objData[ "head" ] = new Dictionary<string, object?>
                        {
                            [ "center_screen" ] = pt(toScreen(slider.HitObject.StackedPosition)),
                            [ "alpha" ] = slider.HeadCircle.Alpha,
                            [ "circle_alpha" ] = slider.HeadCircle.CirclePiece.Alpha,
                            [ "approach_alpha" ] = slider.HeadCircle.ApproachCircle.Alpha,
                            [ "approach_scale" ] = slider.HeadCircle.ApproachCircle.Scale.X,
                            [ "state" ] = slider.HeadCircle.State.Value.ToString(),
                            [ "judged" ] = slider.HeadCircle.Judged,
                            [ "is_hit" ] = slider.HeadCircle.IsHit,
                        };
                        objData[ "ball" ] = new Dictionary<string, object?>
                        {
                            [ "center_screen" ] = pt(ballScreen),
                            [ "alpha" ] = slider.Ball.Alpha,
                        };
                        objData[ "tail" ] = new Dictionary<string, object?>
                        {
                            [ "center_screen" ] = pt(toScreen(slider.HitObject.StackedEndPosition)),
                            [ "alpha" ] = slider.TailCircle.Alpha,
                            [ "judged" ] = slider.TailCircle.Judged,
                            [ "is_hit" ] = slider.TailCircle.IsHit,
                        };
                        objData[ "repeats" ] = repeats;
                        objData[ "ticks" ] = ticks;
                        break;
                    }

                    case DrawableSpinner spinner:
                    {
                        float discScale = ( spinner.Body.Drawable as ArgonSpinner )?.Disc.DiscScale ?? 1f;

                        objData[ "type" ] = "spinner";
                        objData[ "center_screen" ] = pt(toScreen(spinner.HitObject.StackedPosition));
                        objData[ "progress" ] = spinner.Progress;
                        objData[ "is_spinning" ] = spinner.RotationTracker.IsSpinning.Value;
                        objData[ "total_rotation" ] = spinner.Result.TotalRotation;
                        objData[ "spm" ] = spinner.SpinsPerMinute.Value;
                        objData[ "disc_scale" ] = discScale;
                        break;
                    }
                }

                objects.Add(objData);
            }

            return new Dictionary<string, object?>
            {
                [ "frame_index" ] = frameIndex,
                [ "gameplay_time" ] = gameplayTime,
                [ "frame_stable_time" ] = frameStableTime,
                [ "rate" ] = osuRuleset.FrameStableClock.Rate,
                [ "playfield" ] = new Dictionary<string, object?>
                {
                    [ "rect_screen" ] = new[] { playfieldRect.X, playfieldRect.Y, playfieldRect.Width, playfieldRect.Height },
                    [ "scale_to_screen" ] = scaleToScreen,
                },
                [ "cursor" ] = new Dictionary<string, object?>
                {
                    [ "screen_pos" ] = pt(cursorScreenPos),
                    [ "gamefield_pos" ] = pt(cursorGamefieldPos),
                    [ "scale" ] = cursor?.CursorScale.Value ?? 1f,
                    [ "expanded_scale" ] = cursor?.CurrentExpandedScale.X ?? 1f,
                    [ "visible" ] = cursor?.IsPresent ?? false,
                    [ "pressed_actions" ] = osuRuleset.KeyBindingInputManager.PressedActions.Select(a => a.ToString()).ToArray(),
                },
                [ "objects" ] = objects,
            };

            static float[] pt(Vector2 v) => new[] { v.X, v.Y };
        }
    }
}
