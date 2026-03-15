# Feature Spec — Buildathon Project
# This file is the single source of truth for what is being built.
# The AI editor should reference this file before writing any code.
# Do NOT add features that are not listed here.

## What this app does
The problem: Requests come in verbally or on WhatsApp, you're the sole executor, and they vanish before they're acted on. The solution: A shared mobile-friendly board where anyone on the team can drop a request in 30 seconds, and you manage it to done.

## Context
This is a buildathon project being built in a single day (~8 hours).
The user is building a web app from scratch using AI-assisted coding tools.
The goal is a working demo by 5:15 PM, not a production-ready product.
Prioritise shipping over polish. Working beats perfect.

## Build plan
The project is structured as a series of iterations.
Each iteration should be completed end-to-end before starting the next.
Iteration 0 is mandatory. The rest are stretch goals in priority order.
If the user is behind schedule, skip to the next iteration or cut scope.

### Iteration 0 — Magic moment (20 min, terminal only, no UI)
Script: save request (title + body + requester name) to DB, list all with status in terminal

### Iteration 1 — First real feature with UI (~1 hr)
Mobile web page — name picker dropdown, submit form (title + body), board shows all requests

### Iteration 2 — Second feature or improvement (~1 hr)
Status controls for you (Requested → In Progress → Done) + image upload on submit

### Iteration 3 — Polish, auth, or secondary features (~1 hr)
Detail view — tap a request to see full body, image, requester, timestamp

### Iteration 4 — Nice-to-haves (~30 min)
Filter by status + tag as Bug vs Feature

## What has been explicitly cut (do NOT build these)
Nothing specified — but always prefer less scope over more.

## Technical constraints
- No real database required — use JSON arrays or in-memory data for v1
- No user authentication needed until Iteration 3 at the earliest
- Desktop only — no mobile responsiveness needed
- Use basic Tailwind for styling — no custom CSS
- console.log for error handling is fine
- alert() instead of toast notifications is fine
- Page refresh instead of reactive state updates is fine

## How to use this file
- Before building any feature, check: is it listed above?
- Before adding scope, check: is it in the cuts list?
- When the user says "checkpoint", commit with a descriptive message
- When the user asks for something not in this spec, push back:
  "That's not in the feature spec. Want to add it to a later iteration?"# Feature Spec — Buildathon Project
# This file is the single source of truth for what is being built.
# The AI editor should reference this file before writing any code.
# Do NOT add features that are not listed here.

## What this app does
The problem: Requests come in verbally or on WhatsApp, you're the sole executor, and they vanish before they're acted on. The solution: A shared mobile-friendly board where anyone on the team can drop a request in 30 seconds, and you manage it to done.

## Context
This is a buildathon project being built in a single day (~8 hours).
The user is building a web app from scratch using AI-assisted coding tools.
The goal is a working demo by 5:15 PM, not a production-ready product.
Prioritise shipping over polish. Working beats perfect.

## Build plan
The project is structured as a series of iterations.
Each iteration should be completed end-to-end before starting the next.
Iteration 0 is mandatory. The rest are stretch goals in priority order.
If the user is behind schedule, skip to the next iteration or cut scope.

### Iteration 0 — Magic moment (20 min, terminal only, no UI)
Script: save request (title + body + requester name) to DB, list all with status in terminal

### Iteration 1 — First real feature with UI (~1 hr)
Mobile web page — name picker dropdown, submit form (title + body), board shows all requests

### Iteration 2 — Second feature or improvement (~1 hr)
Status controls for you (Requested → In Progress → Done) + image upload on submit

### Iteration 3 — Polish, auth, or secondary features (~1 hr)
Detail view — tap a request to see full body, image, requester, timestamp

### Iteration 4 — Nice-to-haves (~30 min)
Filter by status + tag as Bug vs Feature

## What has been explicitly cut (do NOT build these)
Nothing specified — but always prefer less scope over more.

## Technical constraints
- No real database required — use JSON arrays or in-memory data for v1
- No user authentication needed until Iteration 3 at the earliest
- Desktop only — no mobile responsiveness needed
- Use basic Tailwind for styling — no custom CSS
- console.log for error handling is fine
- alert() instead of toast notifications is fine
- Page refresh instead of reactive state updates is fine

## How to use this file
- Before building any feature, check: is it listed above?
- Before adding scope, check: is it in the cuts list?
- When the user says "checkpoint", commit with a descriptive message
- When the user asks for something not in this spec, push back:
  "That's not in the feature spec. Want to add it to a later iteration?"