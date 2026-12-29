/* stdrate_florida. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data stdrate_florida;
  length age $5;
  input age events years @@;
datalines;
00-04 0 953785 05-14 0 1997935 15-24 4 1885014 25-34 14 1957573 35-44 43 2356649 45-54 72 2088000 55-64 70 1548371 65-74 126 1447432 75-84 136 1087524 85+ 73 335944
;
%start(stdrate_florida)
%keep(StrataStats StdRate CrudeRate)
proc stdrate data=stdrate_florida refdata=stdrate_florida method=direct stat=rate(mult=100000) plots=none;
  population event=events total=years;
  reference total=years;
  strata age / stats;
run;
%done()
%show
