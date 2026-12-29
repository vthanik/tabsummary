/* rates_two_groups. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data rates_two_groups;
  input events years @@;
  g=_n_;
datalines;
11 800 21 3011
;
%start(rates_two_groups)
%keep(Effect StdRate)
proc stdrate data=rates_two_groups method=mh stat=rate effect=ratio;
  population group=g event=events total=years;
run;
%done()
%show
