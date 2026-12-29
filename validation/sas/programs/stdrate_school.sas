/* stdrate_school. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data stdrate_school;
  do smoking='Yes','No ';
  do pet='Yes','No ';
  do grade='K-1','2-3','4-5';
  input cases children @@;
  output; end; end; end;
datalines;
109 807 106 791 112 868 168 1329 162 1337 183 1594 284 2403 266 2237 273 2279 414 3398 372 3251 382 3270
;
%start(stdrate_school)
%keep(StrataStats StrataEffect StdRiskDiff Effect StdRisk)
proc stdrate data=stdrate_school method=mh stat=risk effect=diff plots=none;
  population group(order=internal)=smoking event=cases total=children;
  strata pet grade / order=data stats effect;
run;
%done()
%show
