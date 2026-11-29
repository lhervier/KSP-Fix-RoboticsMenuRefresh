# Robotics Menu Refresh Fix

> [!IMPORTANT]
> **This mod is no longer maintained here.** It has been merged into **[No More Workarounds](https://github.com/lhervier/KSP-Fix-NoMoreWorkarounds)**,
> a single pack of fixes for KSP 1.12: this fix now lives in [its documentation](https://github.com/lhervier/KSP-Fix-NoMoreWorkarounds/tree/main/docs/robotics/robotics-menu-refresh).
>
> If you installed it, remove its `GameData/KSPFixRoboticsMenuRefresh` folder before installing No More Workarounds,
> or its patches would be applied twice.

**⚠️ Not finished yet.** This is a new fix, not a finished mod. The code and the conclusions on this page can still change.

A fix for stock KSP 1.12, kept as small as possible: a Harmony postfix. It is a mod of its own, built on top of
[KSP Community Fixes](https://github.com/KSPModdingLibs/KSPCommunityFixes), the base most players run. Here is what it
fixes:

> **After a load, the part action window of a robotic part shows controls that do nothing.** A locked hinge or rotation
> servo, or one whose motor is off, offers a target angle and a traverse rate you can drag without effect; a rotor
> whose motor is off offers its RPM limit. Click the lock or the motor once and back, and they disappear, as they should
> have from the start.

<img src="imgs/hinge-stock.gif" width="640" alt="A locked G-11 hinge on Minmus, just loaded: its part action window shows Target Angle and Traverse Rate; the target angle is dragged to 0 and back without the hinge moving; the hinge is unlocked and locked again, and both fields disappear">

*KSP 1.12.5 with the Breaking Ground expansion and KSP Community Fixes 1.41.1, without this mod, the protocol of
[A locked hinge](#a-locked-hinge). The game is in French: « Angle cible » is Target Angle, « Verrouillé » is Locked.
Circled in red, on every animation of this page: the controls in question, and the lock and motor switches.*

The game does mean to hide these controls: it hides them as soon as the lock or the motor is clicked. It just fails to
do it once when the part starts, because of the order in which the part sets its window up: see
[The culprit](#the-culprit). This mod does it once more, when the part has started.

**How this was made.** The investigation and the code were written with Claude, Anthropic's AI
assistant. Everything here was reviewed and validated by a human — me. I am saying so up front, because
contributions made with an AI deserve a closer look than others, and because some people would rather
stop reading here. That look should be quick: the stock code involved is named and quoted on this page, and the fix is
a short postfix that calls back a method of the game.

## Why it matters

It only touches the part action window: the part behaves the same with this mod and without it. But a control that is
there and does nothing is confusing. A player who opens the window of a locked hinge sees a target angle, drags it,
sees nothing move, and wonders whether the hinge is stuck, whether the lock works, or whether a mod broke something.
Then the same window, a few clicks later, shows the same hinge, in the same state, without that control.

## The culprit

A hinge (`ModuleRoboticServoHinge`), a rotation servo (`ModuleRoboticRotationServo`) and a rotor
(`ModuleRoboticServoRotor`) show or hide the controls that depend on their lock and their motor in `UpdatePAWUI`, which
the game calls while their part action window is open. To avoid doing it every frame, `UpdatePAWUI` only does it when
the lock or the motor has changed since its last call, and records their state:

```csharp
// ModuleRoboticServoHinge.UpdatePAWUI (KSP 1.12); ModuleRoboticRotationServo is the same
if ((prevServoMotorIsEngaged == servoMotorIsEngaged || currentScene != UI_Scene.Flight) && (prevServoIsMotorized == servoIsMotorized || currentScene != UI_Scene.Editor) && prevServoIsLocked == servoIsLocked)
{
    base.UpdatePAWUI(currentScene);
    return;
}
if (targetAngleUIField != null)
{
    targetAngleUIField.SetSceneVisibility(currentScene, servoIsMotorized && servoMotorIsEngaged && !servoIsLocked);
}
// ... the traverse rate the same way ...
prevServoMotorIsEngaged = servoMotorIsEngaged;
prevServoIsMotorized = servoIsMotorized;
prevServoIsLocked = servoIsLocked;
```

The rotor does the same with its RPM limit, shown in flight only while its motor is on.

To set the window up when the part starts, `BaseServo.OnStart` records the motor's state as changed, and calls
`UpdatePAWUI` at its very end. But the hinge, the rotation servo and the rotor call `base.OnStart` first, and look up
their controls only after it returns:

```csharp
// ModuleRoboticServoHinge.OnStart (KSP 1.12); ModuleRoboticRotationServo and ModuleRoboticServoRotor are alike
base.OnStart(state);
// ...
base.Fields.TryGetFieldUIControl<UI_FloatRange>("targetAngle", out targetAngleUIField);
// ...
base.Fields.TryGetFieldUIControl<UI_FloatRange>("traverseVelocity", out traverseVelocityUIField);
// ...
base.Fields["traverseVelocity"].guiActive = !hideUITraverseVelocity;
```

So that first call finds no control to hide, hides nothing, and records the state all the same. The controls keep the
visibility their declaration gives them, shown, and the next calls see nothing that has changed: they stay shown until
the player clicks the lock or the motor. The piston (`ModuleRoboticServoPiston`) looks up its target extension before
calling `base.OnStart`, and is not affected.

In the editor, `BaseServo.OnStart` does not call `UpdatePAWUI`, and the first call, when the window opens, finds the
controls: the editor is not affected either.

## Checking the culprit

KSP 1.12.5 with the Breaking Ground expansion and
[KSP Community Fixes](https://github.com/KSPModdingLibs/KSPCommunityFixes) 1.41.1. The checks are played by hand. Copy
the save into the folder of a sandbox game and load it.

### A locked hinge

[menu-refresh-hinge.sfs](diag/menu-refresh-hinge.sfs): a vessel landed on Minmus, at rest. An X200-16 fuel tank stands
on the ground; on it, a battery, a probe core and an F-12 rotation servo; on the servo, a G-11 hinge, **locked** at 45°,
its motor on; on the hinge, a full FL-T400 fuel tank.

1. Load the save, and open the part action window of the G-11 hinge.
2. Drag **Target Angle**: the hinge does not move.
3. Click **Locked** twice, to unlock the hinge and lock it again.

| Without this mod | With this mod |
|---|---|
| <img src="imgs/hinge-stock.gif" width="400" alt="Without this mod: the locked hinge's window shows Target Angle and Traverse Rate after the load, and hides them once it is unlocked and locked again"> | <img src="imgs/hinge-fixed.gif" width="400" alt="With this mod: the locked hinge's window has no Target Angle after the load; unlocked, it shows Target Angle and Traverse Rate; locked again, it hides them"> |

*Without this mod, steps 1 to 3; with this mod, steps 1 and 3, since there is no target angle to drag. Same save.*

- **Without this mod:** **Target Angle** and **Traverse Rate** are there after the load, though the hinge is locked.
  After step 3, the hinge is locked as before, and they are gone.
- **With this mod:** they are not there after the load. Unlocked, the hinge shows them; locked again, it hides them.

### A rotor whose motor is off

[menu-refresh-rotor.sfs](diag/menu-refresh-rotor.sfs): a small propeller aircraft on the runway of the space centre,
driven by an R121 turboshaft whose **Motor** is turned off.

1. Load the save, and open the part action window of the R121 turboshaft.
2. Drag **RPM Limit**.
3. Click **Motor** twice, to turn it on and off again.

| Without this mod | With this mod |
|---|---|
| <img src="imgs/rotor-stock.gif" width="400" alt="Without this mod: the rotor's window shows RPM Limit after the load though its motor is off; it is dragged to 150 and back; the motor is turned on and off again, and RPM Limit disappears"> | <img src="imgs/rotor-fixed.gif" width="400" alt="With this mod: the rotor's window has no RPM Limit after the load; the motor is turned on, RPM Limit appears; turned off again, it disappears"> |

*Without this mod, steps 1 to 3; with this mod, steps 1 and 3, since there is no RPM limit to drag. Same save.*

- **Without this mod:** **RPM Limit** is there after the load, though the motor is off. After step 3, the motor is off
  as before, and it is gone.
- **With this mod:** it is not there after the load. With the motor on, the rotor shows it; off again, it hides it.

### By script

[run-menu-refresh.py](diag/automation/run-menu-refresh.py) plays these two protocols and those of
[Checked](#checked) but the launch, through [KSP-Util-MCPServer](https://github.com/lhervier/KSP-Util-MCPServer), and
reads what the player reads: the part action windows, and which controls they show. Python 3 only, nothing to install:
start KSP with KSP-Util-MCPServer, copy the `menu-refresh-*.sfs` saves of [diag](diag) into a sandbox game, then run:

```
python run-menu-refresh.py --folder <your sandbox game> --out out
```

It takes under a minute, takes a screenshot of each window as loaded, and prints a list of checks, each PASS or FAIL,
then exits with 0 when all pass, 1 otherwise. The checks marked (fix) are what this mod promises: without it, they fail
and the others pass. With it:

```
PASS hinge: loaded locked, motor on
PASS (fix) hinge: locked, no Target Angle nor Traverse Rate after the load
PASS hinge: unlocked, Target Angle and Traverse Rate shown
PASS hinge: locked again, Target Angle and Traverse Rate hidden
PASS rotation servo: unlocked, motor on, Target Angle and Traverse Rate shown after the load
PASS rotation servo: loaded locked
PASS (fix) rotation servo: locked, no Target Angle nor Traverse Rate after the load
PASS hinge: loaded unlocked, motor off
PASS (fix) hinge: motor off, no Target Angle nor Traverse Rate after the load
PASS hinge: motor turned on, Target Angle and Traverse Rate shown
PASS rotor: loaded with its motor off
PASS (fix) rotor: motor off, no RPM Limit after the load
PASS rotor: motor turned on, RPM Limit shown
PASS rotor: motor turned off again, RPM Limit hidden
PASS piston: loaded locked, no Target Extension
15 of 15 checks passed
```

## The fix

A postfix of the `OnStart` of the hinge, the rotation servo and the rotor, in flight only: it records the lock as
changed, and calls `UpdatePAWUI` once more. This time the controls have been looked up, and `UpdatePAWUI` shows or
hides them as it does whenever the lock or the motor changes, then records the state back. Its switch is in
[Settings](#settings), on by default.

**Why not record the lock as changed and let the next call do it.** While the part action window is closed,
`BaseServo.FixedUpdate` records the lock's state at every physics step: the change would be forgotten before the window
opens.

**Why not record the motor's state as changed instead.** `BaseServo` uses the recorded motor state to tell whether the
player turned the motor off by hand; a wrong value there until the next call could keep a motor turned off by hand from
staying off.

At `Debug` (see [Settings](#settings)), `KSP.log` gets one line for each part whose window is set:

```
[KSPFixRoboticsMenuRefresh] [DEBUG] hinge.01 (…) of …: part action window refreshed (locked True, motorized True, motor engaged True)
```

## Checked

Played by hand, in the install of [Checking the culprit](#checking-the-culprit), with this mod and without it.

- **A locked rotation servo.** [menu-refresh-rotation.sfs](diag/menu-refresh-rotation.sfs): the vessel of
  [A locked hinge](#a-locked-hinge), its F-12 rotation servo locked too. Load the save and open the window of the F-12.
  Without this mod, **Target Angle** and **Traverse Rate** are there; with this mod, they are not.
- **A hinge whose motor is off.** [menu-refresh-motor-off.sfs](diag/menu-refresh-motor-off.sfs): a vessel landed on
  Minmus, the same X200-16, battery and probe core; on them, a G-11 hinge, unlocked, its **Target Angle** at 60° and its
  **Motor** off; on the hinge, a full FL-T400 fuel tank, which the hinge lets sag. Load the save and open the window of
  the G-11. Without this mod, **Target Angle** and **Traverse Rate** are there; with this mod, they are not. With this
  mod, turn the **Motor** on: both appear, and the hinge goes back to 60°.
- **A locked piston.** The piston was never affected. [menu-refresh-piston.sfs](diag/menu-refresh-piston.sfs): a
  vessel landed on Minmus, the same X200-16, battery and probe core; on them, a 1P4 piston, locked, retracted; on the
  piston, a full FL-T400 fuel tank. Load the save and open the window of the 1P4: it has no **Target Extension**, with
  this mod and without it.
- **A launch.** The rotor of [A rotor whose motor is off](#a-rotor-whose-motor-is-off), its motor turned off in the
  editor, launched to the runway. With this mod, **RPM Limit** is not in its window.
- **Servos that should show their controls.** With this mod, the unlocked F-12 rotation servo of
  [menu-refresh-hinge.sfs](diag/menu-refresh-hinge.sfs), its motor on, still shows **Target Angle** after the load,
  and the rotor of [A rotor whose motor is off](#a-rotor-whose-motor-is-off), launched with its motor on, shows
  **RPM Limit**. Locks and motors clicked after the load show and hide the controls as without this mod.

## Install

Copy the `GameData\KSPFixRoboticsMenuRefresh` folder into the `GameData` folder of KSP. It needs
[Harmony](https://github.com/KSPModdingLibs/HarmonyKSP), as KSP Community Fixes does. It only acts on the hinges,
rotation servos and rotors of the Breaking Ground expansion.

## Settings

`GameData\KSPFixRoboticsMenuRefresh\PluginData\settings.cfg` is read once, when KSP starts:

```
// Sets the part action window of a hinge, rotation servo or rotor right once the part has started in flight, after a
// load or a launch.
refreshServoMenus = True

// How much the mod writes to KSP.log: Error, Warning, Info or Debug.
logLevel = Info
```

- With `refreshServoMenus = False`, nothing is patched: the windows behave as on stock.
- At `Debug`, the mod writes one line for each part whose window is set.

## Build

Set `KSPDIR` to the folder of a KSP install with Harmony in its `GameData`, then run `build.bat`: it
compiles `GameData\KSPFixRoboticsMenuRefresh\KSPFixRoboticsMenuRefresh.dll`. Installing is up to you.

## License

[MIT](LICENSE).
