/* multtest_trend. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data multtest_trend;
  input dose 1. (effect1-effect10)(1.);
datalines;
00010010000
00000000001
00000000010
00000000000
00100000000
11001010010
10001100101
10100001000
10010000001
11010000100
20111011101
21111110110
21001011010
20111101111
21010111001
;
%start(multtest_trend)
%keep(PValues)
proc multtest data=multtest_trend;
  class dose;
  test ca(effect1-effect10 / uppertailed);
  contrast 'Trend' 0 1 2;
run;
%done(uppertailed)
%keep(PValues)
proc multtest data=multtest_trend;
  class dose;
  test ca(effect1-effect10);
  contrast 'Trend' 0 1 2;
run;
%done()
%show
