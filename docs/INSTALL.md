# Install

**English** · [Français](INSTALL.fr.md) · [Back to the README](../README.md)

No experience with Blender needed. Do the steps in order.

> **Version 0.9.0 is for Macs with Apple silicon, Windows and Linux (64-bit Intel or AMD).** The same file works on all three. Windows PCs with an ARM processor (Snapdragon, some Surface models) have [their own](#windows-pcs-with-an-arm-processor).

> **Already use Blender?** Your own workspaces and projects stay. You can [go back](#uninstall-and-get-the-old-blender-back).

## 1. Get Blender

1. Go to **[blender.org/download](https://www.blender.org/download/)** and download Blender. It is free. You need version **5.2 or later**.
2. Install it. On a Mac, drag Blender into the **Applications** folder.
3. Open Blender once. A welcome window, **Quick Setup**, asks for your language: choose it, leave the rest, and click **Continue**. Then quit Blender.

## 2. Download the files

| File | Where |
|---|---|
| `nemo_kit-0.9.0-windows-x64-mac-linux.zip` | the [Releases page](../../../releases) of this repository |
| `nemo_kit-0.9.0-windows-arm.zip`, only for Windows PCs with an ARM processor | the same page |
| Kease for Blender (optional) | [davideboscolo.com](https://davideboscolo.com/product/kease-extension-for-after-effects/) |

**Do not unzip** the add-on files. On a Mac, Safari may unzip them by itself: turn off *Safari › Settings › General › Open "safe" files after downloading*, and download again.

### Windows PCs with an ARM processor

Their file holds one more part, the JavaScript engine that runs animation expressions on these PCs: `nemo_js-0.16.2-py3-none-win_arm64.whl`. On December 28, 2026, Windows Defender showed "Trojan:Script/Wacatac.B!ml" to one person for it. **We believe it is a false alarm**: it is the open source QuickJS engine, its source code is in this repository, and [none of the 68 antivirus engines on VirusTotal flagged it](https://www.virustotal.com/gui/file/83818c5867d11c347803403c3a068fd79a494d3c10aa2b3c00561cb2591e50f4) that day.

The other PCs do not need this part, so the main file does not have it. If you see the alert with the ARM file, do not force it: let Windows remove it and [tell us](https://github.com/mysteropodes/nemo-for-blender/issues). If Blender says that the main file is not for this platform, take the ARM one.

## 3. Install Nemo Kit

1. Open Blender, and drag `nemo_kit-0.9.0-windows-x64-mac-linux.zip` from the Finder (or your file manager) onto the Blender window.
2. A small window opens. Keep **User Default** and **Enable Add-on** as they are, and click **OK**.

![Dropping the zip on Blender](media/install-02-drop-zip.png)

If dragging does nothing: **Edit › Preferences… › Get Extensions**, small arrow **⌄** at the very top right, **Install from Disk…**, and choose the file. That page offers to go online: you do not need to.

For **Kease**, do the same with its own zip. Then quit Blender.

## 4. Create the Motion tab

You do this once.

1. Open Blender, then **Edit › Preferences… › Add-ons**.
2. Search for **Nemo Kit** and click the small arrow to unfold it.
3. Click **Create the Motion workspace**.
4. In the small window, keep **Nemo Kit look** ticked. Keep **Motion design shortcuts** ticked to find your keys where you left them. Unticked, Blender's own keys stay in the comp; `P` `S` `R` `T` `U` still work in the timeline. Tick **Always start this way** if you want Blender to open on Motion every time.
5. Click **Create**, and close the Preferences.

![The button in the Preferences](media/install-03-create.png)

The **Motion** tab opens, with an empty comp called `Comp 1`.

![The Motion tab at first launch](media/install-04-motion-tab.png)

Early trials called this tab “After”. A project made with one of them is renamed when you open it.

> **Always start this way** replaces Blender's startup file. If you made your own, copy it first. It is called `startup.blend`, in this folder (replace `5.2` with your Blender version, `5.3` for example):
>
> - Mac: `~/Library/Application Support/Blender/5.2/config/`
> - Windows: `%APPDATA%\Blender Foundation\Blender\5.2\config\`
> - Linux: `~/.config/blender/5.2/config/`

## 5. Choose your language

The interface follows Blender's language: French if Blender is in French, Simplified Chinese if it is in Simplified Chinese, English otherwise. If you chose your language in step 1, there is nothing to do.

To change it later: **View › Language**, then **close and reopen Blender**.

![The Language menu](media/install-05-language.png)

## 6. Allow online access (optional)

Two things need the Internet: updates, and sending feedback from Blender. Everything else works offline.

In **Edit › Preferences… › System**, tick **Allow Online Access**. While the box is off, Nemo Kit never goes online.

## Update

**By itself.** Once online access is allowed (step 6), Nemo Kit asks this repository once a day whether a newer version exists. If there is one, a button installs it. Tick **Install automatically** in the Nemo Kit preferences and it installs by itself. **Check for updates**, in the same place, looks right away. It only reads the list of versions: nothing about you or your projects is sent.

**By hand.**

1. Download the new `nemo_kit-….zip`.
2. Drag it onto Blender and click **OK**, as in step 3. It replaces the old one.
3. Close and reopen Blender.

Step 4 does not need to be done again, unless the release notes say so. If you used AE Timeline with an earlier version of Nemo Kit, you no longer need it for Nemo Kit: your projects are carried over when you open them.

## Uninstall, and get the old Blender back

**Only want Blender's own menus back for a moment?** In a comp: **View › Original Blender commands**.

**Only want your own colors back?** **Edit › Preferences… › Add-ons**, unfold **Nemo Kit**, and click **Previous appearance**. Turning Nemo Kit off does it too.

To remove everything, follow this order:

1. Open Blender, then **Edit › Preferences…**. Uninstall from inside Blender, not by deleting the folder: that is how the colors, font and borders you had come back by themselves. What you changed yourself since then stays as it is.
2. On the left, click **Get Extensions**. Under **Installed**, click the small arrow **⌄** next to **Nemo Kit**, then **Uninstall**. Do the same for Kease if you no longer want it.
3. Quit Blender.
4. Only if you ticked **Always start this way**: in the folder shown in step 4, put your copy of `startup.blend` back. If you had none, delete `startup.blend`: Blender returns to its own startup screen.

![The Nemo Kit entry in the Preferences](media/install-08-previous-appearance.png)

## Opening a project without Nemo Kit

A project you save with Nemo Kit opens in plain Blender, on a computer that does not have it. Layers, keys, folders, effects, expressions and animated texts play and render the same.

- **Blending modes look close in the view, and exact in the render.** To have them exact in the view too, allow the file to run its scripts when Blender asks (**Allow Execution**). Only do so for a project you trust.
- **Save the project normally before you hand it over.** Blender's automatic backups do not hold all of this.
- Without Nemo Kit, expressions and animated texts are frozen as they were when you saved: they play, but they cannot be edited.
- A text layer that shows more than 1,500 different texts keeps only the one shown when you saved.
- If you turn Nemo Kit off and then save, every layer becomes visible all the time. Turn it off after saving, not before.

## Something is wrong

**I do not see the Motion tab.** Do step 4. The workspace belongs to the project: in a project made without it, do step 4 again. The button is there as long as the project has no Motion tab.

**The menus are Blender's, not After Effects'.** You are not in a comp: click the **Motion** tab. If you are, untick **View › Original Blender commands**.

**A shortcut does nothing.** The mouse must be over the comp or the timeline: in Blender, a key goes to the panel under the mouse. On Windows and Linux, use `Ctrl` where this documentation says `Cmd`.

**The panels are narrow, or cut off.** Make the Blender window as large as you can. You can also drag the edge of a panel to widen it.

**Half the interface is in another language.** Close and reopen Blender.

**A script does not work.** Some use parts of After Effects that do not exist here. A `.jsxbin` script never works.

**On Linux, a shortcut with `Ctrl + Alt` does something else.** Your desktop keeps it for itself: change it in the settings of your desktop.

**I imported a video and the comp is slow.** Lower the resolution in the bar under the comp. The export keeps full quality.

**Something else?** Tell us from Blender, in a comp:

1. **Help › Record My Actions**, then show the problem. Click the red **Stop recording** button at the top.
2. The panel opens. Write what happened, in one sentence or more. **Show list** shows the actions that will be attached: commands and settings only, never a layer name, a file name or text you typed.
3. Choose **Send from here** (no GitHub account, but **Preferences › System › Allow Online Access** must be on) or **Open on GitHub** (a form already filled in opens in your browser, and you need an account). Then click **Send**.

Your message can be read by anyone on GitHub: leave out anything private. For an idea or a comment, go straight to **Help › Send Feedback…**. **Help › See Existing Feedback** shows what others said. Without Blender: [open an issue](../../../issues).
