# Runs at Blender startup: enable the MCP addon once Blender has finished
# initialising (startup scripts run before addon paths are scanned, so enabling
# directly from register() fails with "No module named 'blender_mcp'").
# The addon then auto-starts its socket server on localhost:9876, reachable only
# inside this container's network namespace, which the mcp sidecar shares.
import addon_utils
import bpy


def _enable_blender_mcp():
    addon_utils.modules(refresh=True)
    mod = addon_utils.enable("blender_mcp", default_set=True, persistent=True)
    print("BlenderMCP startup: addon", "enabled" if mod else "FAILED to enable")
    return None  # run once


def _use_gpu_for_cycles():
    """Render Cycles on the NVIDIA GPU when one is visible (OptiX, else CUDA); stay on CPU otherwise."""
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = kind
            except TypeError:
                continue
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == kind]
            if devs:
                for d in prefs.devices:
                    d.use = d.type == kind
                print("BlenderMCP startup: Cycles on", kind, [d.name for d in devs])
                return None
        prefs.compute_device_type = "NONE"
        print("BlenderMCP startup: no GPU for Cycles, using CPU")
    except Exception as e:  # never block startup on this
        print("BlenderMCP startup: GPU setup failed:", e)
    return None


def register():
    bpy.app.timers.register(_enable_blender_mcp, first_interval=1.0, persistent=True)
    bpy.app.timers.register(_use_gpu_for_cycles, first_interval=2.0, persistent=True)


def unregister():
    pass
