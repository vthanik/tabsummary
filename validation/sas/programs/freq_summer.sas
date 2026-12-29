/* freq_summer. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data freq_summer;
  do gender='boys ','girls';
  do internship='yes','no';
  do enrollment='yes','no';
  input count @@;
  output; end; end; end;
datalines;
35 29 14 27 32 10 53 23
;
%start(freq_summer)
%keep(ChiSq FishersExact CMH)
proc freq data=freq_summer order=data;
  tables gender*internship*enrollment / chisq cmh1 noprint;
  weight count;
run;
%done()
%keep(ChiSq FishersExact)
proc freq data=freq_summer order=data;
  tables internship*enrollment / chisq noprint;
  weight count;
run;
%done(all)
%show
