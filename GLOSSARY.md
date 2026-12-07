# AgoraIQ

AgoraIQ turns real interviews, hearings and surveys into a coded corpus and
runs paired "what if" simulations grounded in what people actually said.

## People

**Researcher**:
The primary user: a social scientist with their own fieldwork material who
has never used a terminal.
_Avoid_: user, operator, analyst

**Reviewer**:
Someone who only reads a **Study**'s results, such as an advisor, a peer
reviewer or a policymaker.
_Avoid_: viewer, stakeholder

## Studies

**Study**:
One research question together with its **Sources**, its **Runs** and its
**Report**; the unit a **Researcher** creates, names and returns to.
_Avoid_: project, workspace, session

**Example study**:
A read-only **Study** on public data that anyone can open to see what
AgoraIQ does.
_Avoid_: demo, sample, sandbox

**Study step**:
One stage of working on a **Study**, in this order: **Sources**, **Coding**,
**Adjudication**, **Twin World**, **Report**.
_Avoid_: tab, view, page

**Lab**:
The advanced area for evaluation, ablation and comparing **Runs**, outside
the **Study step** sequence.
_Avoid_: experiments page

## Material

**Source**:
One piece of material in a **Study**: an uploaded file, a fetched public page
or document, or a built-in dataset.
_Avoid_: input, document, file

**Source bundle**:
A saved, reusable recipe for fetching a set of **Sources** from public
providers.
_Avoid_: template, pack, connector

**Reader**:
The service that turns a public web page into text for a **Source**: local by
default, or an opt-in third party.
_Avoid_: scraper, crawler

## Analysis

**Coding**:
Labelling every passage of the **Sources** with codes, done twice by two
independent coders.
_Avoid_: tagging, annotation pass

**Adjudication**:
A **Researcher** deciding the passages where the two coders disagree.
_Avoid_: review queue, conflict resolution

**Twin World**:
A pair of simulations from the same start, one unchanged and one with an
intervention, so the difference comes from the intervention.
_Avoid_: A/B test, sandbox, scenario

**Run**:
One complete execution of a **Study**'s pipeline, recorded in the provenance
ledger and never changed afterwards.
_Avoid_: job, experiment, execution

**Report**:
What a **Study** hands to a **Reviewer**: the replication package and its
offline single-file explorer.
_Avoid_: export, output

**Published page**:
A read-only static copy of a **Study**'s results that anyone can open without
installing AgoraIQ; the public **Example study** is one.
_Avoid_: demo site, static export

## Setup

**Model connection**:
The choice between offline (deterministic, reproducible) and an online
language model, with the details needed to reach it.
_Avoid_: LLM settings, endpoint config

**Launcher**:
The double-click file that starts AgoraIQ for a **Researcher** and opens it in
their browser.
_Avoid_: installer, start script
