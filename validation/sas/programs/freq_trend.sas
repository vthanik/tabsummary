/* freq_trend. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data freq_trend;
  do dose=0 to 4;
  do adverse='No ','Yes';
  input count @@;
  output; end; end;
datalines;
26 6 26 7 23 9 18 14 9 23
;
%start(freq_trend)
%keep(TrendTest Measures CrossTabFreqs)
proc freq data=freq_trend;
  tables dose*adverse / trend measures cl;
  exact trend / maxtime=60;
  weight count;
run;
%done()
%show
