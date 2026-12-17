# Local card add-ons

Use a local card add-on to show read-only Home Assistant readings on a page you already have. For a single card, **Admin → Cards → Cards by scene → Add card** is the simplest route.

## Use an example file

1. Connect Home Assistant and enable the page the card belongs to. In **Admin → Cards → Local card add-ons**, find the **custom-cards** folder for this installation.
2. Copy a supplied **.json.example** file out of the program folder, remove **.example** from the copy's name, and replace the fictional entity IDs with IDs from your own Home Assistant. Set **enabled** to **true** for cards you want.
3. Put the copy in **custom-cards** and restart Radio Valley Live. Check the add-on status in Admin. Use a protected viewer to see the card; file-based add-ons are hidden in Guest Mode and when their readings are unavailable.

## If a card doesn't appear

- Keep the app-data folder, **custom-cards**, and each definition accessible only to the app owner. Use ordinary local files rather than links or shortcuts.
- Use lowercase filenames ending in **.json**. Start the name with a letter and use letters, digits, underscores or hyphens (up to 40 characters before the extension).
- Keep at most eight definition files, each no larger than 12 KiB. The viewer supports up to 24 custom cards overall and up to eight per page, including those made in Admin.
- Keep the example's **schema: 1** and its **cards** array. Check the page, exact entity ID, and reading availability in Home Assistant. Keep each card key unique within its definition.

Back up the private app-data folder before upgrading. Keep edited definitions there, not in the program folder or a public Git repository. Card definitions don't need secrets, camera links, scripts, or device-control actions.
