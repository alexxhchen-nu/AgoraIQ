# React for the Workbench and Example study; vanilla for the offline explorer

The interactive Workbench and the public **Example study** move to one React
application (built in `frontend/`, output committed so installs never need
Node), and the vanilla Workbench is deleted once the React one reaches
parity and the owner approves. The offline `explorer.html` inside each
**Report** stays vanilla: replication packages need a small file that a
reviewer can read without a build, and a React bundle is about 30 to 90
times larger.

## Considered Options

- Keep both Workbenches long term: rejected, double maintenance for every
  feature.
- React everywhere, including `explorer.html`: rejected for the size and
  readability of replication packages.
- Stay vanilla: rejected because the owner wants Glisse, beUI and Bencho
  components and richer motion, which are React-only.
