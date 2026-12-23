"""Build-time patch for build123d-mcp's VTK renderer: overlay dark feature edges
and add a key light, so headless renders read clearly to a vision model
(stock output is flat-coloured with no edges). Fails the build if the anchor moved."""
import pathlib, sys
import build123d_mcp.tools.render as r

p = pathlib.Path(r.__file__)
s = p.read_text()
anchor = "        renderer.AddActor(actor)\n        actor_count += 1\n"
if anchor not in s:
    sys.exit("patch_render: anchor not found; review render.py for this build123d-mcp version")
s = s.replace(anchor, anchor + """
        # --- ai3d patch: crease/boundary edges as dark lines ---
        _fe = vtk.vtkFeatureEdges()
        _fe.SetInputData(poly)
        _fe.SetFeatureAngle(25)
        _fe.BoundaryEdgesOn(); _fe.FeatureEdgesOn(); _fe.ManifoldEdgesOff(); _fe.NonManifoldEdgesOff()
        _fe.ColoringOff()
        _fe.Update()
        _em = vtk.vtkPolyDataMapper(); _em.SetInputData(_fe.GetOutput())
        _em.SetResolveCoincidentTopologyToPolygonOffset()
        _ea = vtk.vtkActor(); _ea.SetMapper(_em)
        _ea.GetProperty().SetColor(0.12, 0.12, 0.14); _ea.GetProperty().SetLineWidth(2.0)
        _ea.GetProperty().SetLighting(False)
        renderer.AddActor(_ea)
""", 1)
anchor2 = "    # Camera setup\n"
if anchor2 not in s:
    sys.exit("patch_render: camera anchor not found")
s = s.replace(anchor2, """    # --- ai3d patch: directional key + fill light so faces at different angles shade differently ---
    renderer.RemoveAllLights()
    _k = vtk.vtkLight(); _k.SetLightTypeToCameraLight(); _k.SetPosition(-0.6, 1.0, 1.0); _k.SetIntensity(0.9); renderer.AddLight(_k)
    _f = vtk.vtkLight(); _f.SetLightTypeToCameraLight(); _f.SetPosition(0.8, -0.3, 0.6); _f.SetIntensity(0.35); renderer.AddLight(_f)
""" + anchor2, 1)
p.write_text(s)
print("patch_render: applied to", p)
