/* lifetest_life_table. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data lifetest_life_table;
  input year died withdrawn @@;
  status=1;
  n=died;
  output;
  status=0;
  n=withdrawn;
  output;
datalines;
0 456 0 1 226 39 2 152 22 3 171 23 4 135 24 5 125 107 6 83 133 7 74 102 8 51 68 9 42 64 10 43 45 11 34 53 12 18 33 13 9 27 14 6 23 15 0 30
;
%start(lifetest_life_table)
%keep(LifetableEstimates)
proc lifetest data=lifetest_life_table method=lt intervals=(0 to 15 by 1);
  time year*status(0);
  freq n;
run;
%done()
%show
