using System;
using System.Reflection;
using Expansions.Serenity;
using HarmonyLib;

namespace com.github.lhervier.ksp.fix.roboticsmenurefresh
{
    /// <summary>
    /// Sets the part action window of a hinge, rotation servo or rotor right once the part has started in flight.
    /// UpdatePAWUI shows or hides the fields that depend on the lock and the motor (the target angle and traverse
    /// speed of a hinge or rotation servo, the RPM limit of a rotor), but only when the lock or the motor has changed
    /// since its last call, and it then records their state. BaseServo.OnStart calls it once, at its end, to set the
    /// window up; but the hinge, the rotation servo and the rotor look up those fields only after base.OnStart returns.
    /// That first call finds no field, hides nothing, and records the state all the same: the fields keep the
    /// visibility of their attribute (shown) until the player clicks the lock or the motor. The fix calls UpdatePAWUI
    /// once more after the servo's own OnStart, with the lock state recorded as changed so that it does its work.
    /// </summary>
    internal static class RefreshMenuAtStart
    {
        /// <summary>The lock state UpdatePAWUI compares with; recorded as changed to make it refresh.</summary>
        private static readonly AccessTools.FieldRef<BaseServo, bool> PrevServoIsLocked =
            AccessTools.FieldRefAccess<BaseServo, bool>("prevServoIsLocked");

        /// <summary>BaseServo.UpdatePAWUI, protected and overridden by every servo.</summary>
        private static MethodInfo updatePawUi;

        /// <summary>Patches the OnStart of the three servos that look up their fields after base.OnStart.</summary>
        /// <exception cref="MissingMemberException">A patched or called method does not exist.</exception>
        public static void Install(Harmony harmony)
        {
            updatePawUi = AccessTools.DeclaredMethod(typeof(BaseServo), "UpdatePAWUI", new[] { typeof(UI_Scene) });
            if (updatePawUi == null)
            {
                throw new MissingMemberException(nameof(BaseServo), "UpdatePAWUI");
            }
            foreach (Type type in new[] { typeof(ModuleRoboticServoHinge), typeof(ModuleRoboticRotationServo),
                typeof(ModuleRoboticServoRotor) })
            {
                MethodInfo onStart = AccessTools.DeclaredMethod(type, nameof(PartModule.OnStart));
                if (onStart == null)
                {
                    throw new MissingMemberException(type.Name, nameof(PartModule.OnStart));
                }
                harmony.Patch(onStart, postfix: new HarmonyMethod(typeof(RefreshMenuAtStart), nameof(OnStartPostfix)));
            }
        }

        /// <summary>
        /// In flight, refreshes the fields of the part action window of <paramref name="__instance"/> that depend on
        /// its lock and its motor. The editor needs nothing: BaseServo.OnStart does not call UpdatePAWUI there, and
        /// the first call, once the window opens, finds the fields.
        /// </summary>
        private static void OnStartPostfix(BaseServo __instance)
        {
            if (!HighLogic.LoadedSceneIsFlight)
            {
                return;
            }
            bool recorded = PrevServoIsLocked(__instance);
            PrevServoIsLocked(__instance) = !__instance.servoIsLocked;
            try
            {
                // Virtual call: the servo's own override, which records the lock state back.
                updatePawUi.Invoke(__instance, new object[] { UI_Scene.Flight });
            }
            catch (Exception e)
            {
                PrevServoIsLocked(__instance) = recorded;
                Log.Error($"Could not refresh the part action window of {Describe(__instance)}: {e}");
                return;
            }
            if (Log.IsDebugEnabled)
            {
                Log.Debug($"{Describe(__instance)}: part action window refreshed (locked {__instance.servoIsLocked}, " +
                    $"motorized {__instance.servoIsMotorized}, motor engaged {__instance.servoMotorIsEngaged})");
            }
        }

        /// <summary>Names the servo's part and vessel, for the log.</summary>
        private static string Describe(BaseServo servo)
        {
            Part part = servo.part;
            return $"{part.partInfo?.name ?? part.name} ({part.persistentId}) of {part.vessel?.vesselName}";
        }
    }
}
