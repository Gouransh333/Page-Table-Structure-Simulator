# Project 2 – Page Table Structure Simulator

## Objective
Demonstrate how four operating-system page-table organisations translate a selected virtual page to a physical frame, using one consistent sparse data set and clear educational diagrams.

## Structures demonstrated
1. Single-Level Page Table
2. Multilevel (Hierarchical) Page Table
3. Hashed Page Table
4. Inverted Page Table

## Address-space model
- 8-bit VPN: 0–255
- 256 possible virtual pages per process
- 16 physical frames: 0–15
- Two-level paging uses a 4-bit Level-1 index and a 4-bit Level-2 index
- Hashed paging uses `(PID * 3 + VPN) % 5`

## Required interaction
The user selects PID 101 or 202 and VPN 0–255. Every diagram and result is regenerated from that same selection so all four structures remain logically consistent.

## Educational focus
The simulator emphasizes the lookup path: virtual page → page-table structure → physical frame. It intentionally excludes unrelated operating-system features such as page replacement, TLB simulation, disk scheduling, and file management.
