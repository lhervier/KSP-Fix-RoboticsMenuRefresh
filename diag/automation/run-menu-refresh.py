"""Plays the protocols of "Checking the culprit" and "Checked": loads each save, opens the part action window of a
hinge, a rotation servo, a rotor or a piston, and reads which controls it shows, before and after the lock or the motor
is clicked.

It drives KSP through KSP-Util-MCPServer, a mod that answers HTTP requests on 127.0.0.1, and needs nothing but
Python 3: no AI, no package to install. Start KSP with KSP-Util-MCPServer installed, copy the menu-refresh-*.sfs saves
of the diag folder into a sandbox game, wait for the main menu, then run:

    python run-menu-refresh.py --folder <your sandbox game> --out out

The controls are read by the names of their fields, so the language of the game does not matter. For each save it
takes a screenshot of the window as loaded, prints a list of checks, each PASS or FAIL, and exits with 0 when all
pass, 1 otherwise. The checks marked (fix) are what the mod promises: without it, they fail and the others pass. KSP
is left running at the end.
"""
import argparse
import json
import os
import sys
import time
import urllib.request

URL = None

HINGE = "hinge.01"            # G-11 hinge
ROTATION = "rotoServo.02"     # F-12 rotation servo
ROTOR = "RotorEngine.02"      # R121 turboshaft
PISTON = "piston.04"          # 1P4 piston

# The controls the game hides on a locked servo or one whose motor is off.
SERVO_CONTROLS = ("targetAngle", "traverseVelocity")


def call(tool, **args):
    """Calls one tool of KSP-Util-MCPServer and returns its answer, decoded from JSON when it is JSON."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": tool, "arguments": args}}).encode()
    request = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=900) as response:
        result = json.loads(response.read())["result"]
    text = result["content"][0].get("text", "") if result["content"] else ""
    if result.get("isError"):
        raise RuntimeError(tool + ": " + text)
    try:
        return json.loads(text)
    except ValueError:
        return text


def log(*parts):
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


def part_id(name):
    """The id of the first part of the active vessel named name."""
    for part in call("list_parts"):
        if part["name"] == name:
            return part["id"]
    raise RuntimeError("no part %s on the active vessel: is the save the right one?" % name)


def window(answer, part):
    """The items of the open part action window of part, by field name, from an answer of read_part_menus."""
    for menu in answer:
        if menu["part"] == part:
            return {item["name"]: item for item in menu["items"] if item.get("name")}
    raise RuntimeError("the part action window of part %s is not open" % part)


def open_window(part):
    """Opens the part action window of part, alone, and returns its items by field name."""
    return window(call("part_menu", action="open", part=part), part)


def click(part, field):
    """Clicks a switch of the open window of part as the player does, and returns the window's items afterwards.
    Right after a load, the game ignores the window for a moment (the vessel is being put in physics): retried."""
    deadline = time.time() + 20
    while True:
        try:
            answer = call("click_part_menu_field", part=part, field=field)
            break
        except RuntimeError as e:
            if time.time() > deadline:
                raise
            log("click refused, again in a second:", e)
            time.sleep(1)
    time.sleep(0.5)
    return window(call("read_part_menus"), part)


def shown(items, names):
    """Whether every field of names is in the window."""
    return all(name in items for name in names)


def hidden(items, names):
    """Whether no field of names is in the window."""
    return not any(name in items for name in names)


def main():
    global URL
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", required=True, help="the sandbox game under saves/ the saves were copied into")
    parser.add_argument("--out", default="out", help="where the screenshots go")
    parser.add_argument("--port", type=int, default=8770, help="the port of KSP-Util-MCPServer")
    options = parser.parse_args()
    URL = "http://127.0.0.1:%d/mcp/" % options.port
    out = os.path.abspath(options.out)
    os.makedirs(out, exist_ok=True)
    checks = []

    def check(fix, ok, text):
        checks.append((ok, ("(fix) " if fix else "") + text))
        log("PASS" if ok else "FAIL", text)

    def load(save):
        log("loading", save)
        call("load_save", folder=options.folder, save=save)
        time.sleep(1)

    def screenshot(name):
        call("screenshot", path=os.path.join(out, name + ".png"), return_image=False)

    if call("get_state")["scene"] == "MAINMENU":
        call("open_game", folder=options.folder)

    # 1. A locked hinge, its motor on; an unlocked rotation servo under it, its motor on.
    load("menu-refresh-hinge")
    hinge = part_id(HINGE)
    items = open_window(hinge)
    screenshot("hinge")
    check(False, items["servoIsLocked"]["value"] is True and items["servoMotorIsEngaged"]["value"] is True,
          "hinge: loaded locked, motor on")
    check(True, hidden(items, SERVO_CONTROLS), "hinge: locked, no Target Angle nor Traverse Rate after the load")
    items = click(hinge, "servoIsLocked")
    check(False, items["servoIsLocked"]["value"] is False and shown(items, SERVO_CONTROLS),
          "hinge: unlocked, Target Angle and Traverse Rate shown")
    items = click(hinge, "servoIsLocked")
    check(False, items["servoIsLocked"]["value"] is True and hidden(items, SERVO_CONTROLS),
          "hinge: locked again, Target Angle and Traverse Rate hidden")
    items = open_window(part_id(ROTATION))
    check(False, items["servoIsLocked"]["value"] is False and shown(items, SERVO_CONTROLS),
          "rotation servo: unlocked, motor on, Target Angle and Traverse Rate shown after the load")

    # 2. The same vessel, its rotation servo locked too.
    load("menu-refresh-rotation")
    items = open_window(part_id(ROTATION))
    screenshot("rotation")
    check(False, items["servoIsLocked"]["value"] is True, "rotation servo: loaded locked")
    check(True, hidden(items, SERVO_CONTROLS),
          "rotation servo: locked, no Target Angle nor Traverse Rate after the load")

    # 3. A hinge unlocked, its motor off.
    load("menu-refresh-motor-off")
    hinge = part_id(HINGE)
    items = open_window(hinge)
    screenshot("motor-off")
    check(False, items["servoIsLocked"]["value"] is False and items["servoMotorIsEngaged"]["value"] is False,
          "hinge: loaded unlocked, motor off")
    check(True, hidden(items, SERVO_CONTROLS), "hinge: motor off, no Target Angle nor Traverse Rate after the load")
    items = click(hinge, "servoMotorIsEngaged")
    check(False, items["servoMotorIsEngaged"]["value"] is True and shown(items, SERVO_CONTROLS),
          "hinge: motor turned on, Target Angle and Traverse Rate shown")

    # 4. A rotor, its motor off.
    load("menu-refresh-rotor")
    rotor = part_id(ROTOR)
    items = open_window(rotor)
    screenshot("rotor")
    check(False, items["servoMotorIsEngaged"]["value"] is False, "rotor: loaded with its motor off")
    check(True, hidden(items, ("rpmLimit",)), "rotor: motor off, no RPM Limit after the load")
    items = click(rotor, "servoMotorIsEngaged")
    check(False, items["servoMotorIsEngaged"]["value"] is True and shown(items, ("rpmLimit",)),
          "rotor: motor turned on, RPM Limit shown")
    items = click(rotor, "servoMotorIsEngaged")
    check(False, items["servoMotorIsEngaged"]["value"] is False and hidden(items, ("rpmLimit",)),
          "rotor: motor turned off again, RPM Limit hidden")

    # 5. A locked piston: never affected.
    load("menu-refresh-piston")
    items = open_window(part_id(PISTON))
    screenshot("piston")
    check(False, items["servoIsLocked"]["value"] is True and hidden(items, ("targetExtension",)),
          "piston: loaded locked, no Target Extension")

    call("part_menu", action="close")
    for ok, text in checks:
        print("PASS" if ok else "FAIL", text)
    passed = sum(1 for ok, _ in checks if ok)
    print("%d of %d checks passed" % (passed, len(checks)))
    sys.exit(0 if passed == len(checks) else 1)


main()
