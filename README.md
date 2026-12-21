# Formulate

Formulate is a native Windows desktop automation utility designed for testing, stress-testing, and generating synthetic response datasets for Google Forms.

Built with Python, Playwright, and CustomTkinter, Formulate removes the need to write or maintain hardcoded browser scripts for individual surveys. Users can paste a Google Form link, automatically scan its multi-page structure and question types, define custom pools of answers, and execute controlled test runs with real-time progress logging.

## Table of Contents

1. [Overview and Architecture](#overview-and-architecture)
2. [Feature Breakdown](#feature-breakdown)
3. [Installation Guide](#installation-guide)
   - [Option A: Standalone Windows Installer](#option-a-standalone-windows-installer-recommended-for-end-users)
   - [Option B: Running from Source Code](#option-b-running-from-source-code-for-developers)
4. [Step-by-Step User Guide](#step-by-step-user-guide)
5. [Response Pool Syntax and Weighting](#response-pool-syntax-and-weighting)
6. [Presets and Configuration Management](#presets-and-configuration-management)
7. [Building from Source and Packaging](#building-from-source-and-packaging)
8. [Limitations and Responsible Use](#limitations-and-responsible-use)

---

## Overview and Architecture

Traditional form-filling scripts require developers to inspect HTML elements manually, hardcode XPaths or CSS selectors, and rewrite navigation logic whenever a form changes.

Formulate separates the automation engine from the form configuration through a two-layer architecture:

- **Automation Engine (`form_engine.py`):** Uses Microsoft Playwright (Chromium) to render live Google Forms, traverse multi-section forms by detecting pagination controls, extract question titles and input types directly from the Document Object Model (DOM), and execute randomized submissions with human-like pacing and confirmation checks.
- **Desktop Interface (`form_gui.py`):** Provides a responsive, multi-threaded CustomTkinter graphical user interface. Browser scanning and submission loops run on background daemon threads, keeping the desktop window responsive while users monitor logs, track progress, or abort execution.

<img width="1917" height="1078" alt="Screenshot 2026-12-21 154016" src="https://github.com/user-attachments/assets/9fceac0f-eebd-40c6-9bc5-917c6b0f4b1c" />

## Feature Breakdown

### 1. Automatic URL Normalization

Users can paste different variations of a Google Form URL, including editor links (`/edit`), shortened share links, or URLs containing tracking parameters (`?usp=sf_link`).

When the URL field loses focus or a scan begins, Formulate parses the form identifier and converts the address into a clean `/viewform` endpoint.

### 2. Automated Multi-Page Form Scanner

Clicking **Auto-Scan Form** launches a browser session that inspects the live form.

The scanner:

- Detects visible question containers (`div[role="listitem"]`) on the active page.
- Extracts exact question headings while removing required-field asterisks (`*`) and excess whitespace.
- Identifies supported input types and populates editable response pools with available choices.
- Fills temporary dummy values to pass required-field validation, clicks **Next** across each section, and maps every question to its corresponding page number.

### 3. Supported Question Types

Formulate recognizes and interacts with four primary Google Forms input types:

- **Multiple Choice (`radio`):** Locates `role="radio"` elements and selects an option at random from the configured pool using exact `aria-label` matching.
- **Checkboxes (`checkbox`):** Locates `role="checkbox"` elements and selects a randomized subset of between one and four options, or up to the pool size.
- **Dropdown Menus (`dropdown`):** Interacts with Google Forms' custom `role="listbox"` components, triggers the dropdown overlay, filters out the default **Choose** placeholder, and clicks the target `role="option"`.
- **Short Answer and Paragraph (`text`):** Locates `input[type="text"]` and `textarea` fields and inserts a randomly selected string from the user's custom text pool.

### 4. Customizable Response Pools

Every scanned or manually added question card contains an editable multi-line text area representing its response pool.

Users can remove unwanted choices, add custom text paragraphs, or duplicate specific entries to control the distribution of selected responses.

### 5. Manual Question Editor

Forms with dynamic conditional logic or branching sections may contain questions that cannot be reached in a single linear scan.

Users can click **+ Add Question Manually** to create custom question cards by specifying:

- Target page number
- Input type
- Exact question title
- Response pool

Unnecessary cards can be removed with a single click.

### 6. Headless Mode Toggle

Users can toggle **Headless Mode (Hide Browser)** from the main control bar.

- **Visible Mode (unchecked):** Opens a visible Chromium window so users can observe the automation, verify element selection, or complete manual sign-in prompts if required.
- **Headless Mode (checked):** Runs scanning and submission loops in the background without displaying a browser window.

### 7. Submission Loop and Confirmation Verification

Formulate checks for a successful submission rather than assuming that clicking a button is enough.

During each iteration, it:

- Traverses pages dynamically until the **Submit** button is reached.
- Waits for Google Forms' **Your response has been recorded** confirmation text before incrementing the progress counter.
- Clicks **Submit another response** and introduces a randomized delay of 2–4 seconds between runs.
- Stops safely and reports the cause in the log console if a network timeout, missing element, or verification prompt interrupts the process.

### 8. Non-Blocking Execution and Stop Control

Users can specify a target submission count and monitor live status updates (`Progress: X / Y`) alongside a timestamped activity log.

Clicking **Stop** signals the background worker thread to finish its current step cleanly and close the browser without crashing the application.

### 9. JSON Preset System

Complete form configurations can be exported to a `.json` file using **Save Preset (JSON)** and reloaded using **Load Preset (JSON)**.

Presets include:

- Sanitized form URL
- Target submission count
- Headless preference
- Page numbers
- Question types
- Custom response pools

## Installation Guide

### Option A: Standalone Windows Installer (Recommended for End Users)

End users do not need Python, Playwright, or any developer dependencies installed.

1. Download `Formulate_Setup.exe` from the repository's **Releases** section.
2. Double-click `Formulate_Setup.exe` to launch the installation wizard.
3. **Windows SmartScreen note:** Because the executable is not signed with a commercial Authenticode certificate, Windows Defender SmartScreen may display a prompt stating **Windows protected your PC**.
4. Follow the on-screen prompts to select an installation directory and optionally create a Desktop shortcut.
5. Launch Formulate from the Desktop or Windows Start Menu.

### Option B: Running from Source Code (For Developers)

#### Prerequisites

- Python 3.10 or higher
- Windows 10 or Windows 11
- macOS and Linux may also be compatible when running directly through Python, although taskbar AppUserModelID calls are Windows-specific.

#### Setup Steps

1. **Clone or download the repository** into a local directory:

   ```bash
   git clone https://github.com/pixrog/formulate.git
   cd formulate
   ```

2. **Install the required Python libraries:**

   ```bash
   py -m pip install customtkinter playwright
   ```

3. **Install the Chromium browser binary required by Playwright:**

   ```bash
   py -m playwright install chromium
   ```

4. **Launch the application:**

   ```bash
   py form_gui.py
   ```

## Step-by-Step User Guide

### 1. Enter the Form URL

Copy the link to your Google Form and paste it into the **Google Form URL** field at the top of the window.

Clicking outside the field automatically formats the link to end in `/viewform`.

### 2. Scan the Form Structure

Click **Auto-Scan Form**.

Wait while Formulate opens the form, moves through each page, and populates the scrollable workspace with cards for every detected question.

### 3. Configure Response Pools

- For `radio`, `checkbox`, and `dropdown` questions, the scanner automatically lists the available options. Delete any lines you do not want selected.
- For `text` questions, replace the default placeholder lines with your own text responses. Enter one response per line.

### 4. Save Your Configuration (Optional)

Click **Save Preset (JSON)** to store your setup locally so you can reuse or share the same form profile later.

### 5. Set Run Parameters

- Enter the desired number of iterations in the **Submissions Count** field.
- Leave **Headless Mode** unchecked for your first one or two test runs so you can verify that every question is filled accurately.
- After verification, enable **Headless Mode** if you want subsequent runs to execute in the background.

### 6. Execute and Monitor

Click **Start Submissions**.

Monitor the log console and progress indicator at the bottom of the window. Click **Stop** if you need to halt execution early.

## Response Pool Syntax and Weighting

Formulate parses each question's text area line by line.

- **One entry per line:** Press Enter after each response. Do not wrap entries in quotation marks (`"..."`) or separate them with trailing commas. Every character on a line is treated literally.
- **Commas inside sentences:** Standard punctuation, including commas, apostrophes, and periods, is supported.
- **Blank lines:** Empty or whitespace-only lines are automatically ignored.
- **Probability weighting:** Every valid line has an equal probability of being selected. To make a specific choice or text response appear more frequently, add the same line multiple times.

### Example Text Pool

```text
A private mood tracker with simple daily check-ins.
Short guided breathing exercises and stress-relief activities.
Easy access to a counsellor or trusted support resources.
Study stress management tools and reminders to take breaks.
```

## Presets and Configuration Management

Presets are stored as human-readable UTF-8 JSON files.

Developers and advanced users can create or edit preset files outside the GUI using the following schema:

```json
{
  "url": "https://google.com",
  "count": "50",
  "headless": true,
  "questions": [
    {
      "page": 1,
      "type": "radio",
      "title": "Age Group",
      "pool": [
        "13 - 15",
        "16 - 18",
        "Above 18"
      ]
    },
    {
      "page": 2,
      "type": "text",
      "title": "What feature would help you most?",
      "pool": [
        "A daily reflection tool to help students recognise their emotions.",
        "Simple techniques for dealing with exam anxiety."
      ]
    }
  ]
}
```

## Building from Source and Packaging

To compile Formulate into a standalone Windows executable and installer:

### 1. Install PyInstaller

```bash
py -m pip install pyinstaller
```

### 2. Bundle Chromium Locally

Set `PLAYWRIGHT_BROWSERS_PATH=0` so Playwright stores the browser binary inside its package directory, allowing it to be included in the build.

```bat
set PLAYWRIGHT_BROWSERS_PATH=0
py -m playwright install chromium
```

### 3. Compile the Executable

Ensure `app_icon.ico` is in the root directory, then run:

```bash
py -m PyInstaller --clean --noconfirm --onedir --windowed --icon="app_icon.ico" --add-data="app_icon.ico;." --collect-all customtkinter --collect-all playwright --name "Formulate" form_gui.py
```

This generates the standalone application folder at:

```text
dist\Formulate\
```

### 4. Create the Windows Installer

Open `installer.iss` in the Inno Setup Compiler and press **Ctrl + F9** to package `dist\Formulate\` into:

```text
Output\Formulate_Setup.exe
```

## Limitations and Responsible Use

- **Intended purpose:** Formulate is designed for software QA testing, form validation, UI stress testing, and generating synthetic datasets for surveys you own or have explicit permission to test.
- **Authentication and anti-abuse protections:** Formulate does not bypass CAPTCHAs, Google account sign-in requirements, or rate-limiting protections. If a form restricts responses to one per user or requires organizational login, authenticate manually in visible (non-headless) mode.
- **Grid questions:** Multiple-choice grids and checkbox grids are not currently auto-scanned and should be excluded or tested separately.
