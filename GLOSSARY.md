# Clip5

Clip5 is a floating clipboard-history widget for Ubuntu GNOME. It captures short text values copied to the system clipboard and keeps a small, user-curated set available for re-copying.

## Language

**Entry**:
A non-empty text value captured from the system clipboard, with its capture time and pinned state.
_Avoid_: Item, clip, record, snippet

**Capture**:
The act of accepting clipboard text into Clip5 as an **Entry**, after the **Sensitive Filter** and **Deduplication**.
_Avoid_: Record, listen, sniff, poll

**Recents**:
The most recently **Captured** **Entries** that are not **Pins**, ordered newest first, up to the **Recents Capacity**. One more such **Entry** evicts the oldest one.
_Avoid_: History, buffer, queue, stack

**Recents Capacity**:
The user-chosen maximum number of **Recents**, five by default.
_Avoid_: Size, limit, history length

**Pin**:
An **Entry** the user has protected from eviction. **Pins** are displayed above **Recents** and do not occupy **Recents** slots.
_Avoid_: Favorite, bookmark, lock, saved item

**Pin Limit**:
The user-chosen maximum number of **Pins** that may exist at once, five by default.
_Avoid_: Pin capacity, max pins

**Archive**:
An opt-in, size-capped record of past **Captures** that outlives eviction from **Recents**, holding one record per distinct text. It is off by default, is not shown on the **HUD**, and is emptied only on explicit request, never by deleting or clearing **Entries**.
_Avoid_: History, log, database, backup

**Copy-back**:
Writing an existing **Entry** to the system clipboard from the **HUD**.
_Avoid_: Paste, re-copy, auto-paste

**Loop Guard**:
The mechanism that prevents a **Copy-back** from being **Captured**.
_Avoid_: Echo suppression, deduplication, debounce

**Deduplication**:
The rejection of a **Capture** whose text already belongs to an **Entry**. An **Entry** in **Recents** becomes the newest; a **Pin** remains a **Pin**.
_Avoid_: Duplicate check, dedupe

**Pause**:
A session-scoped state in which clipboard text is not **Captured**. Existing **Entries** remain visible.
_Avoid_: Incognito, disable, stop

**Sensitive Filter**:
A configurable set of patterns that marks clipboard text as ineligible for **Capture**. It applies only at **Capture**: existing **Entries** that match a newly added pattern remain until the user deletes them.
_Avoid_: Blacklist, blocklist, denylist, scrubber

**HUD**:
The always-on-top floating window that displays **Pins** and **Recents**.
_Avoid_: Widget, overlay, popup

**Notice**:
A short-lived message on the **HUD** explaining why a user action did not take effect, such as reaching the **Pin Limit** or a failed **Copy-back**.
_Avoid_: Toast, alert, banner, error message

**Pill**:
The collapsed form of the **HUD**, showing a compact handle and the number of **Entries**.
_Avoid_: Mini-mode, collapsed window, dock

**Sticky**:
The **HUD** property of appearing on every workspace. Not the same as **Always-on-top**.
_Avoid_: Pinned, topmost

**Always-on-top**:
The **HUD** property of stacking above normal windows. Not the same as **Sticky**.
_Avoid_: Sticky, topmost
