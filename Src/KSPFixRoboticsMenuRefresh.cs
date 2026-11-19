using System;
using System.Reflection;
using HarmonyLib;
using UnityEngine;

namespace com.github.lhervier.ksp.fix.roboticsmenurefresh
{
    /// <summary>
    /// Installs the fix the settings turn on, once, when KSP starts: from then on, the part action window of a hinge,
    /// rotation servo or rotor shows, as soon as the part has started in flight, the fields the game means it to show.
    /// </summary>
    [KSPAddon(KSPAddon.Startup.Instantly, true)]
    public class KSPFixRoboticsMenuRefresh : MonoBehaviour
    {
        private const string HarmonyId = "com.github.lhervier.ksp.fix.roboticsmenurefresh";

        private void Start()
        {
            Settings.Load();
            string version = typeof(KSPFixRoboticsMenuRefresh).Assembly
                .GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion;
            Log.Info($"Version {version}, refreshServoMenus {Settings.RefreshServoMenus}, log level {Log.Level}");
            if (!Settings.RefreshServoMenus)
            {
                return;
            }
            try
            {
                RefreshMenuAtStart.Install(new Harmony(HarmonyId));
                Log.Info("Servo menu refresh installed");
            }
            catch (Exception e)
            {
                Log.Error("Could not install the servo menu refresh, a loaded servo can still show fields it does not " +
                    $"use, as without it: {e}");
            }
        }
    }
}
