-- Seed v1 definitions from Sunday wealth-check spec (Dec 2026).
-- Idempotent: skips keys that already have a current version.
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'body_weight',1,'Body weight','physical','goal','lbs',207.5,'lte',7,'avg','Weekly average of logged weigh-ins; plateau goal, no status.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='body_weight' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'resting_heart_rate',1,'Resting heart rate','physical','goal','bpm',55,'lte',7,'avg','Weekly average over days with data; goal, no status.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='resting_heart_rate' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'net_worth',1,'Net worth','financial','goal','USD',1000000,'gte',7,'latest','Sunday Simplifi snapshot; ladder goal, no status.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='net_worth' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'weight_change_1w',1,'Weight change in the last week','physical','metric','lbs',-1,'lte',7,'diff','This week avg body weight minus last week avg; + = gained.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='weight_change_1w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'sleep_avg_1w',1,'Avg sleep per night in the last week','physical','metric','hours',7.8333,'gte',7,'avg','Avg nightly asleep hours; target 7h50m.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='sleep_avg_1w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'workouts_4w',1,'Workouts in the last 4 weeks','physical','metric','sessions',9,'gte',28,'sum','Trailing 4-week sum; vacation-adjusted expected in reader.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='workouts_4w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'steps_avg_1w',1,'Avg steps per day in the last week','physical','metric','steps',10000,'gte',7,'avg','Weekly average daily steps.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='steps_avg_1w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'days_on_plan_1w',1,'Days on-plan in the last week','physical','metric','days',7,'gte',7,'sum','Fri-Thu count reported Friday; social meals never break a day.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='days_on_plan_1w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'supplement_days_4w',1,'Supplement days in the last 4 weeks','physical','metric','days',24,'gte',28,'sum','Distinct supplement days; vacation-excluded, 1 miss/week allowed.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='supplement_days_4w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'journal_entries_4w',1,'Journal entries in the last 4 weeks','mental','metric','entries',1,'gte',28,'sum','Distinct completed journal due dates.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='journal_entries_4w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'hindi_days_1w',1,'Days I practiced Hindi in the last week','mental','metric','days',6,'gte',7,'sum','Duolingo completed-lesson days, Sun-Sat.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='hindi_days_1w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'therapy_sessions_14d',1,'Therapy sessions in the last 14 days','mental','metric','sessions',1,'gte',14,'sum','Strict trailing 14d; 2 per 4 weeks cadence; vacation-aware.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='therapy_sessions_14d' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'train_breathing_1w',1,'Train breathing in the last week','mental','metric','sessions',2,'gte',7,'sum','Current week vs 2; vacation-aware.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='train_breathing_1w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'meditative_baths_4w',1,'Meditative baths in the last 4 weeks','mental','metric','baths',10,'gte',28,'sum','10 of 12 scheduled; vacation-adjusted.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='meditative_baths_4w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'bears_games_watched_1w',1,'Bears games watched in the last week','mental','metric','games',NULL,NULL,7,'sum','TODO target: every game played that week (variable); bye/off-season unscored.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='bears_games_watched_1w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'solo_hangouts_4w',1,'Solo friend hangouts in the last 4 weeks','social','metric','hangouts',2,'gte',28,'sum','Solo 1-on-1 only; vacation-aware.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='solo_hangouts_4w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'poker_nights_4w',1,'Poker nights in the last 4 weeks','social','metric','nights',2,'gte',28,'sum','From Jan 7 2027; vacation-aware.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='poker_nights_4w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'dates_4w',1,'Dates in the last 4 weeks','social','metric','dates',3,'gte',28,'sum','Date nights with Ash; vacation-aware.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='dates_4w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'lily_calls_14d',1,'Calls with Lily in the last 14 days','social','metric','calls',1,'gte',14,'sum','Strict trailing 14d; check-off without call does not count.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='lily_calls_14d' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'parents_calls_4w',1,'Calls with parents in the last 4 weeks','social','metric','calls',1,'gte',28,'sum','From Jan 30 2027; vacation-aware.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='parents_calls_4w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'flowers_ash_4w',1,'Flowers/snack/love letter for Ash in last 4 weeks','social','metric','times',1,'gte',28,'sum','Trailing 4-week sum vs 1.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='flowers_ash_4w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'pct_takehome_invested',1,'% of take-home pay invested in joint brokerage','financial','metric','percent',NULL,NULL,30,'ratio','TODO target unset; not yet tracking. Monthly contributions / paychecks into Joint Main Savings.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='pct_takehome_invested' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'screen_time_avg_1w',1,'Avg daily screentime in the last week','time','metric','hours',2,'lte',7,'avg','Avg daily total, Fri-Thu report; under 2h/day.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='screen_time_avg_1w' AND is_current);
INSERT INTO wealth.metric_definition (metric_key,version,name,wealth,kind,unit,target_value,comparison,window_days,aggregation,formula_text,valid_from)
SELECT 'empty_sundays_4w',1,'Empty Sundays in the last 4 weeks','time','metric','sundays',3,'gte',28,'sum','Kept Sundays 10AM-4PM; from Jan 3 2027; vacation blank.', DATE '2026-12-25'
WHERE NOT EXISTS (SELECT 1 FROM wealth.metric_definition WHERE metric_key='empty_sundays_4w' AND is_current);
