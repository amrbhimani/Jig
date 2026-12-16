# jig-cad: the Jig engine

The local engine behind [Jig](https://github.com/amrbhimani/Jig), an engineering partner for robot design that runs inside Claude Code. It installs the `jig` command and the `jig` Python package: robot snapshots, the robot audit, a part builder on the OpenCascade kernel (through build123d), exact measurement, checks against a design brief, pictures, a 3D viewer, closed-form physics, STEP/STL/3MF export, Fusion scripts, and an MCP server (`jig mcp`).

```bash
uv tool install --python 3.12 jig-cad    # once it is published; until then, see the guide
jig --version
jig testrobot make robot
jig audit robot/snapshot
```

The guide, written for robotics students, is at <https://github.com/amrbhimani/Jig/tree/main/docs/guide>.

MIT licence.
