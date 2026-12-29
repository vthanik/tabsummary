/* freq_eyes_hair. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data freq_eyes_hair;
  length eyes hair $6;
  input region eyes $ hair $ count @@;
datalines;
1 blue fair 23 1 blue red 7 1 blue medium 24 1 blue dark 11 1 green fair 19 1 green red 7 1 green medium 18 1 green dark 14 1 brown fair 34 1 brown red 5 1 brown medium 41 1 brown dark 40 1 brown black 3
2 blue fair 46 2 blue red 21 2 blue medium 44 2 blue dark 40 2 blue black 6 2 green fair 50 2 green red 31 2 green medium 37 2 green dark 23 2 brown fair 56 2 brown red 42 2 brown medium 53 2 brown dark 54 2 brown black 13
;
%start(freq_eyes_hair)
%keep(ChiSq)
proc freq data=freq_eyes_hair;
  tables eyes*hair / chisq;
  weight count;
run;
%done()
%keep(ChiSq)
proc freq data=freq_eyes_hair order=data;
  weight count;
  tables eyes*hair / chisq;
run;
%done(order as in data)
%show
