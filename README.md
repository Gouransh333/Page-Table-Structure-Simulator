# Page Table Structure Simulator

An interactive **Operating Systems Mini PBL** built with **Python and Streamlit** to demonstrate how a virtual page is translated to physical memory using four page-table organisations:

1. Single-Level Page Table
2. Multilevel (Hierarchical) Page Table
3. Hashed Page Table
4. Inverted Page Table

The application uses educational memory diagrams instead of ordinary dashboard charts, so a selected virtual page can be followed visually from the virtual address space to its physical frame.

> **Project:** Operating Systems Mini PBL - Project 2  
> **Programme:** B.Tech CSE, II Semester  
> **Institution:** UPES  
> **Faculty:** Dr. Chetan Aggarwal

---

## Application Preview

![Page Table Structure Simulator home screen](screenshots/home.webp)

The same **Process ID (PID)** and **Virtual Page Number (VPN)** are used by all four structures. Changing either input causes Streamlit to rerun the application and regenerate every lookup diagram from the current state.

---

## Features

- Interactive selection of **PID 101 or PID 202**.
- Virtual Page Number selection from **0 to 255**.
- **8-bit VPN** display with upper and lower 4-bit fields.
- Dynamic highlighting of the selected virtual page, page-table entry, lookup path, and physical frame.
- Educational diagrams for all four page-table organisations.
- Valid and invalid/page-not-present states.
- Five hash buckets with collision-chain traversal.
- Global 16-frame inverted page table.
- Structure/storage comparison.
- Built-in consistency check confirming that all four lookup algorithms return the same result.

---

## Quick Start

### 1. Prerequisites

Install **Python 3.9 or newer**. Python 3.10+ is recommended.

Check your installation:

```bash
python --version
```

On some systems the command may be `python3` instead of `python`.

### 2. Clone the repository

```bash
git clone <YOUR-REPOSITORY-URL>
cd page-table-structure-simulator
```

If you downloaded the repository as a ZIP instead, extract it and open a terminal inside the extracted folder.

### 3. Optional: create a virtual environment

**Windows:**

```bash
python -m venv .venv
.venv\Scripts\activate
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 4. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 5. Run the simulator

```bash
python -m streamlit run app.py
```

Streamlit will normally open the application automatically. If it does not, open the local address shown in the terminal, usually:

```text
http://localhost:8501
```

To stop the server, return to the terminal and press **Ctrl+C**.

---

## First Test After Installation

Use:

```text
Process ID: 101
Virtual Page Number: 3
```

Expected result:

```text
PID 101 · VPN 3 → Physical Frame 5
```

All four page-table structures should return **PFN 5**.

---

# Understanding the Simulator

## Basic Terminology

| Term | Meaning |
|---|---|
| PID | Process ID. Identifies the process whose address is being translated. |
| VPN | Virtual Page Number. Identifies a page in the process's virtual address space. |
| PFN | Physical Frame Number. Identifies the physical-memory frame containing the page. |
| Page Table | Data structure used to translate virtual pages into physical frames. |
| Page Not Present | The selected virtual page has no mapping in the educational sample. |

The simulator models an **8-bit VPN**, giving:

```text
2^8 = 256 virtual pages
VPN range = 0 to 255
```

Physical memory contains:

```text
16 physical frames
Frame range = 0 to 15
```

---

## Sample Mappings

The project intentionally uses sparse mappings so that the differences between the structures are visible.

### PID 101

| VPN | PFN |
|---:|---:|
| 3 | 5 |
| 4 | 9 |
| 5 | 2 |
| 65 | 12 |
| 66 | 7 |
| 200 | 14 |
| 201 | 1 |
| 202 | 11 |
| 203 | 4 |

### PID 202

| VPN | PFN |
|---:|---:|
| 2 | 3 |
| 6 | 8 |
| 7 | 6 |
| 80 | 13 |
| 81 | 10 |
| 240 | 0 |
| 241 | 15 |

These same mappings are used by **every lookup algorithm**. The data representation changes; the final translation does not.

---

# 1. Single-Level Page Table

A single-level page table contains one possible entry for every virtual page of a process.

For this project:

```text
256 possible VPNs → 256 page-table entries per process
```

The VPN directly indexes the table:

```text
Virtual Page → Page Table Entry → Physical Frame
```

Example for PID 101, VPN 3:

```text
VPN 3 → Page-table entry 3 → PFN 5
```

![Single-Level Page Table](screenshots/single-level.webp)

The application displays only the selected **16-page region** in the main diagram to keep the visual readable, while the conceptual page table still contains 256 possible entries.

**Main advantage:** simple direct lookup.  
**Main drawback:** a complete table reserves entries for the full virtual address space even when most pages are unused.

---

# 2. Multilevel Page Table

The 8-bit VPN is divided into two 4-bit indexes:

```text
8-bit VPN
┌────────────┬────────────┐
│ Upper 4 bit│ Lower 4 bit│
│ L1 index   │ L2 index   │
└────────────┴────────────┘
```

For VPN 3:

```text
VPN 3 = 00000011
Upper 4 bits = 0000 → Level-1 index 0
Lower 4 bits = 0011 → Level-2 index 3
```

Lookup path:

```text
VPN → Level-1 Table → Selected Level-2 Table → PFN → Physical Memory
```

![Multilevel Page Table](screenshots/multilevel.webp)

A lower-level table is created only for a 16-page region that contains at least one mapping. This demonstrates why hierarchical paging can save page-table memory for sparse virtual address spaces.

**Main advantage:** lower-level tables do not need to exist for empty regions.  
**Main drawback:** address translation requires an additional lookup level.

---

# 3. Hashed Page Table

The hashed structure uses both the PID and VPN as a lookup key.

The project uses the fixed hash function:

```text
(PID × 3 + VPN) % 5
```

There are **5 hash buckets**.

For PID 101 and VPN 3:

```text
(101 × 3 + 3) % 5
= 306 % 5
= 1
```

Therefore the lookup begins in **Bucket 1**.

If several mappings produce the same bucket number, they form a collision chain. The simulator compares nodes until the exact `(PID, VPN)` pair is found.

```text
PID + VPN
   ↓
Hash Function
   ↓
Selected Bucket
   ↓
Collision Chain
   ↓
Matching Entry
   ↓
Physical Frame
```

![Hashed Page Table](screenshots/hashed.webp)

**Main advantage:** useful for sparse mappings and large address spaces.  
**Main drawback:** collisions may require checking several nodes in a bucket.

---

# 4. Inverted Page Table

Unlike the first three approaches, the inverted table is organised around **physical memory**.

It contains one global entry per physical frame:

| Physical Frame | Process ID | Virtual Page Number |
|---|---|---|
| PFN | PID | VPN |

The simulator contains 16 physical frames, so the global inverted table contains **16 rows**.

Lookup path:

```text
PID + VPN
   ↓
Search Global Inverted Page Table
   ↓
Matching Row
   ↓
Physical Frame
```

![Inverted Page Table](screenshots/inverted.webp)

For PID 101 and VPN 3, the matching row is physical frame 5.

**Main advantage:** table size follows physical memory rather than creating a full virtual-page table for every process.  
**Main drawback:** finding a `(PID, VPN)` pair requires a search or additional lookup support in a real implementation.

---

# Structure Comparison

![Structure and Storage Comparison](screenshots/comparison.webp)

For PID 101 in this educational sample:

| Structure | Conceptual organisation | Main idea |
|---|---|---|
| Single-Level | 256 entries per process | Direct VPN indexing |
| Multilevel | 16 L1 entries + allocated 16-entry L2 tables | Allocate lower levels only for populated regions |
| Hashed | 5 bucket heads + mapping nodes | Hash `(PID, VPN)` and search collision chain |
| Inverted | 16 global frame entries | One entry per physical frame |

The displayed counts are **conceptual entry counts**, not measured byte-level memory consumption. Different structures store different kinds of entries, so the numbers should not be interpreted as equal-sized memory units.

---

## Consistency Check

The application contains a consistency check that runs the same `(PID, VPN)` through all four lookup functions.

![Mappings and consistency check](screenshots/mappings-and-consistency.webp)

For the demonstrated PID 101, VPN 3 case, every structure returns PFN 5.

---

## Required Test Cases

| Test | PID | VPN | Expected result |
|---:|---:|---:|---|
| 1 | 101 | 3 | PFN 5 |
| 2 | 101 | 2 | Page Not Present |
| 3 | 202 | 80 | PFN 13 |
| 4 | 202 | 241 | PFN 15 |
| 5 | 101 | 203 | PFN 4 |

For each test, the **Single-Level, Multilevel, Hashed, and Inverted** lookup functions should agree.

---

## How the Code Is Organised

The complete implementation is in [`app.py`](app.py).

Important functions include:

| Function | Purpose |
|---|---|
| `lookup_single(pid, vpn)` | Directly checks the selected process mapping. |
| `lookup_multilevel(pid, vpn)` | Splits the VPN into 4-bit L1 and L2 indexes. |
| `hash_index(pid, vpn)` | Computes `(PID × 3 + VPN) % 5`. |
| `build_hash_table()` | Creates the five hash buckets and collision chains. |
| `lookup_hashed(pid, vpn)` | Searches the selected hash bucket. |
| `build_inverted_table()` | Builds one row for each of the 16 physical frames. |
| `lookup_inverted(pid, vpn)` | Searches for the matching `(PID, VPN)` row. |
| `all_lookup_results(pid, vpn)` | Cross-checks the result from all four structures. |
| `single_level_html(...)` | Generates the Single-Level educational diagram. |
| `multilevel_html(...)` | Generates the hierarchical diagram. |
| `hashed_html(...)` | Generates buckets and collision-chain visuals. |
| `inverted_html(...)` | Generates the global inverted-table visual. |

The diagrams are generated dynamically from the current Streamlit state; they are **not static screenshots inside the application**.

---

## Project Structure

```text
page-table-structure-simulator/
│
├── app.py
├── requirements.txt
├── README.md
├── PROJECT_BRIEF.md
├── .gitignore
│
├── docs/
│   └── Page_Table_Structure_Simulator_PBL_Report.docx
│
└── screenshots/
    ├── home.webp
    ├── single-level.webp
    ├── multilevel.webp
    ├── hashed.webp
    ├── inverted.webp
    ├── comparison.webp
    ├── mappings-and-consistency.webp
    └── consistency-result.webp
```

---

## Technology Used

- **Python 3**
- **Streamlit**
- Dynamic HTML/CSS generated by Python for the educational diagrams

No database, login system, JavaScript framework, or external diagram package is required.

---

## Troubleshooting

### `streamlit` is not recognized

Run Streamlit through Python instead of calling `streamlit` directly:

```bash
python -m streamlit run app.py
```

### `No module named streamlit`

Install the requirements:

```bash
python -m pip install -r requirements.txt
```

### Wrong Python installation is being used

Check:

```bash
python --version
python -m pip --version
```

Both commands should refer to the Python environment in which you installed the requirements.

### Port 8501 is already in use

Run the app on another port:

```bash
python -m streamlit run app.py --server.port 8502
```

Then open:

```text
http://localhost:8502
```

---

## Educational Scope

This project is an educational simulation. It demonstrates page-table **organisation and lookup**, but it does not model:

- Translation Lookaside Buffers (TLBs)
- Hardware MMU timing
- Page replacement
- Disk paging / swapping
- Dirty pages
- Protection bits
- Real operating-system page-table byte sizes

---

## Team

**Operating Systems Mini PBL - Project 2**  
**B.Tech CSE, II Semester - UPES**

| Student | SAP ID |
|---|---:|
| Gouransh Pahwa | 590022344 |
| Ishita Arun | 590028592 |
| Ujwal Dimri | 590022777 |
| Arpit Sharma | 590021814 |

**Faculty:** Dr. Chetan Aggarwal

---

## Project Report

The detailed PBL submission report, including implementation excerpts and working screenshots, is available here:

[`docs/Page_Table_Structure_Simulator_PBL_Report.docx`](docs/Page_Table_Structure_Simulator_PBL_Report.docx)

---

## References

- Abraham Silberschatz, Peter B. Galvin, Greg Gagne, *Operating System Concepts*, 10th Edition.
- Operating Systems course material on virtual memory and page-table structures.
- Streamlit documentation for the application interface.

---

## Note

This repository is intended for educational demonstration of page-table structures as part of an Operating Systems Mini PBL.
