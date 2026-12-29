# SPU Cost

Home Assistant integration that turns hourly electric and water usage statistics into hourly **cost** statistics for the Energy dashboard, using the Sun Prairie Utilities Rg-2 time-of-day schedule.

- On-peak: Monday-Friday, 8 AM-8 PM. Off-peak: all other hours, plus New Year's Day, Memorial Day, Independence Day, Labor Day, Thanksgiving and Christmas. A fixed-date holiday that falls on a Sunday is counted on Monday.
- Prices are read from `input_number` helpers that you pick during setup.
- Runs every hour. Only the last 10 days are repriced, so a new rate does not change older costs.
- Fixed monthly charges are not included.

Creates `spu_cost:electric_cost` and `spu_cost:water_cost`. Not affiliated with Sun Prairie Utilities.
