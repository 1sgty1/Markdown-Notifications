<div align="center">
<h2>Markdown Notifications</h2>
<h6>Send customizable notifications to host's desktop with modified Markdown and HTML syntax</h6>
</div>
<br>
## What is Markdown Notifications(MD-Notifications)?

**MD-Notifications** is a manager for desktop notifications, that receives them via HTTP requests and displays on host's screen. It supports both HTML for complex customization and a custom dialect of Markdown for simplicity.

## Why MD-Notifications?

Almost any program needs a way of notifying the user and using a simple GET request with query-params for displaying a notification can be a great solution.

## Features
| Feature | Description | Availablity|
|---|---|---|
| Positioning➡ | Positions the notification relative to follow object | indev |
| Notify Sound🔊 | Plays a sound when a notification is received | indev |
| Transparency | Adjusts notification window opacity and makes it click-through | ✅ |
| Follow Mode👉 | Notification follows a screen/cursor/window | indev |
| Themes🎨 | Changes notification window's appearance | indev |
| Buttons🔘 | Customizable buttons that do certain actions | indev |
| Service | Runs notification manager as a service | indev |

## Usage
_Will be revised on release_

1. Start the HTTP server via the python script.
2. Send notifications with GET requests to http://ip:port/
3. Query-params: 
	- time: (default=5.00)
	- - accepts float: Sets time before the notification is removed. (You can remove the notification )
	- scale: (default=1.00)
	- - accepts float: Sets scaling coefficient of the window.
	- img_scale: (default=1.00)
	- - accepts float: Sets scaling coefficient of the images within the notification.
	- img_align: (default=left)
	- - accepts: left, right, center. Aligns every image within the notification.
<br>
	- pos: (default=(0.015;-0.015)) TBA
	- - accepts corners: n/s/w/e/ne/se/sw/nw; or (x;y) object fractional offsets: E.g. (0.5; 0.5) puts upper left corner of a notification window right on the center of a follow object. (-0; -0) acts the same way as se corner putting the right bottom corner of the window in the right bottom corner of the follow object.
	- sound: (default=snap) TBA
	- - accepts urls or local files: https://....; or file://....
	- sound_params TBA
	- - accepts json: {"volume":float[0-1], "range":"hh:mm:ss.ms - hh:mm:ss.ms"}
	- follow: (default=SCursor) TBA
	- - accepts: SCursor, SFocus, Cursor, Focus. SCursor - window follows the screen your cursor is on; SFocus - window follows your screen based on window focus; Cursor - window follows cursor; Focus - window overlays on focused window.
	- opacity: (default=0.85) TBA
	- - accepts float[0-1]
	- theme: (default=your system preference(light/dark)) TBA
	- - accepts css themes by link or local files: https://....css; or file://path_to_theme; or Theme_name(if it's in your default folder)

##Custom MD syntax:
> #* TBA