/* job_satisfaction. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data job_satisfaction;
  do satisfaction='A','B','C','D';
  do income='A','B','C','D';
  input count @@;
  output; end; end;
datalines;
1 2 1 0 3 3 6 1 10 10 14 9 6 7 12 11
;
%start(job_satisfaction)
%keep(FishersExact)
proc freq data=job_satisfaction;
  tables income*satisfaction / fisher;
  weight count;
run;
%done()
%show
