# 0005: Check the interface by driving the real window in-process

- Status: accepted
- Date: 2026-12-07
- Related briefs: PRD-METAEDITOR

## Context

The app is built by agents, and checking a change to behavior means using the window the way a model creator does: opening files, typing, saving, answering prompts. Controller tests call handlers directly, so they miss what only the widgets do: shortcuts, focus, what is visible, how the window looks. Driving the desktop by screenshots and clicks needs the owner's screen and an approval for each app, is slow, and cannot run in CI.

## Options considered

1. **Desktop control by screenshots and clicks (computer use)**: tests the real app as shipped. Needs a free screen and a person to approve access, runs one step per round trip, and breaks on window position and theme.
2. **OS automation (pywinauto, AT-SPI, AppleScript)**: drives real accessibility trees. A different tool per platform, and Qt's accessibility names are incomplete.
3. **A control server inside the app**: drives a running app over a local socket. Adds a network surface to the shipped app and a protocol to maintain.
4. **An in-process driver on pytest-qt**: builds the app with the same wiring as `main()`, acts through widgets, menu actions and key presses on Qt's offscreen platform, and saves screenshots with `QWidget.grab()`. Runs in CI and on any machine without a display. Native file dialogs and OS drag and drop are out of its reach, so it opens files the way a drop does.

## Decision

Option 4. The app's wiring is one function both `main()` and the driver call, so the driver tests what ships. Scenarios live in `tests/ui/`, act only through what a user can reach, and cite the requirements they verify.

## Consequences

A change to behavior can be checked by a scenario a machine runs, and its screenshots can be read by an agent or the owner without anyone at the screen. The driver has to keep up with the interface: a new prompt, field or action gets a driver method before a scenario uses it. Native dialogs and real drag and drop stay unchecked; revisit this if a bug is found there that a scenario could not have caught.
