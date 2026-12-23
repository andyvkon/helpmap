# Exhaustive category/geography contract regression

A deterministic isolated synthetic SQLite fixture covers all 25 canonical API
categories (24 public filters plus legacy shelter umbrella) × 51 states/DC.
Each state has one mapped public record per category; Illinois also has draft
and unmapped fixtures. Verify national category summaries, all 1,275 exact-state
category pages, count/limit/status invariants, and 50 paired category/area checks
for nearby, viewport and exact counts in distant California and Illinois
locations. A separate test verifies non-overlapping emergency/affordable/rental
subcategories and multi-select union. The fixture's coordinates/addresses
are synthetic, no source collection or actual service assertions.

Existing authorized live Staging smoke also compares all 24 public category
badges plus all-resources total to current aggregate data. It retains detailed
housing switching/reset and review checks. It does no new live query fan-out,
uploads no private page data, and logs only pass/fail and category count.
An expired live auth still blocks live results; automated synthetic QA is
not actual nationwide coverage or verified service availability.
