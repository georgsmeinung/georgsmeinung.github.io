# Jorge Nicolau — Personal Website (Modern Design)

This repository contains a personal website and online resume page. The design is quiet and typographic: large headings, generous whitespace, hairline dividers, a neutral palette with a single link color, and light and dark themes.

## About this branch

Every branch of this repository is a different visual style of the same personal site, [jorgenicolau.ar](https://jorgenicolau.ar). The content (bio, resume, projects) is shared; only the design and implementation change. See the [`main` branch README](../../tree/main#readme) for the full list of styles.

**`modern` is the active style**: it is the branch GitHub Pages currently publishes at jorgenicolau.ar.

This style was **composed with generative AI**. The layout, styles, scripts, and documentation were produced with AI coding assistants under Jorge Nicolau's direction, then reviewed and refined by hand.

## Key Features

- **Resp## Key Features

- **Translucent top bar**: A slim sticky navigation bar with a blurred background and a hairline that appears once the page scrolls.
- **Typography first**: The platform system font (SF Pro on Apple devices), with Inter as the fallback elsewhere. Hierarchy comes from size and weight, not color.
- **Spec-sheet resume**: Each resume section is a row with its title on the left and content on the right, separated by hairlines; it collapses to a single column on small screens.
- **Light and dark themes**: Follows the operating system setting by default; the toggle in the top bar overrides it and is remembered in `localStorage`.
- **No frameworks**: Plain HTML, CSS, and a small vanilla JavaScript file. The only external resource is the Inter web font.
- **Print-friendly**: Navigation and footer are hidden when printing; a prebuilt PDF resume is also available for download.

## Contents

- `index.html` — Homepage with introduction, bio, and key facts.
- `projects.html` — Selected projects with short descriptions, technologies, and outbound links.
- `resume.html` — Resume: profile, experience, education, languages, and skills. Its `<main>` element is generated from the Markdown; don't edit it by hand.
- `styles/styles.css` — Stylesheet with design tokens, layout, themes, and print rules.
- `js/site.js` — Theme toggle and navigation bar behavior.
- `jorge-nicolau-resume.md` — Resume content in Markdown: the single source for the resume page and the PDF.
- `jorge-nicolau-resume.pdf` — Downloadable resume, styled like the site. After editing the Markdown, run `python tools/resume-pdf/build.py` (needs Microsoft Edge or Google Chrome): it rebuilds the PDF and `resume.html`, and stamps the PDF and the Markdown with the build date as `vYYYY.MMDD`.
- `tools/resume-pdf/` — Resume build script and the PDF's print stylesheet.
- `images/` — Portrait and favicon.
- `CNAME` — Custom domain routing configuration.
