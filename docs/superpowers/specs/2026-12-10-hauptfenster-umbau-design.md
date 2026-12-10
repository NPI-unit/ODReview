# Main window rework (design, decided in the grill on 2026-12-10)

**Why:** Finn wants more room for the image and fewer controls that do nothing. Settings and workflow go where they belong. Comments become a short discussion between reviewers.

**Decided (Finn, 2026-12-10):**

1. **No tab bars.**
   - Fixed sidebars: "Images" on the left, the image in the centre, "Inspector" on the right.
   - Both sidebars can be shown or hidden with two toolbar buttons and from the View menu.
   - Panels can no longer be pulled out into their own windows.
2. **Settings button.**
   - It gets a gear icon and opens a popover with two tiles:
     - **Program**: opens the old settings dialog, which gains a new field "Your name".
     - **Study**: opens the workflow.
   - ⌘, opens the popover too.
3. **The workflow is its own window.**
   - It holds the chain and the station views.
   - Saving reloads the study in the main window and keeps the open image.
   - A second click brings the open workflow window to the front.
4. **Tool strip without labels when space is short.**
   - All buttons lose their text together, never some of them.
   - Tooltips give the name and the shortcut.
   - Group titles become dividers. The strip never scrolls.
5. **The round bar moves into the image header**, between the file name and "Original"; its own row goes away.
   - When space is short, the file name is elided first.
   - After that, each round shows only its number and count.
6. **I₀ fields are moved with Select.**
   - Only while the fields are shown. On a field, the field wins and the cursor becomes an open hand.
   - A click without movement selects the field's cell. Esc and ⌘Z keep working.
   - The "I₀ field" tool goes away, and with it adding fields by hand.
7. **Comment circles get a discussion.**
   - A click on the number opens a card beside the circle. A line fades from the card towards the cell. The card follows zoom and pan.
   - Entries are tiles in chat style: your own on the right, other people's on the left, each with name and time.
   - Only your own entries can be edited; an edited entry is marked "edited".
   - Anyone can delete any entry, and ⌘Z brings it back.
   - At the bottom: a text field with Cancel and Send. The circle stays until "Delete circle" is chosen.
   - Icons are our own line icons, no emoji.
   - An existing comment becomes the first entry, with time unknown.
   - Who wrote an entry is stored as the name from the Program settings plus a hash of the computer account.
   - The name is filled in from the account's full name. Later the installer will ask for it.

**Not built (Finn, "directly into the app"):** no mockup.

**Left to the builder:**
- Icon shapes.
- Exact spacing, taken from the style.py tokens.
