/* run_survey. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data run_survey;
  input grade spending @@;
  weight=choosen(grade-6,91.2,1025/9,1151/11);
  high=(spending>=10);
  half=mod(_n_,2);
datalines;
7 7 7 7 8 12 9 10 7 1 7 10 7 3 8 20 8 19 7 2 7 2 9 15 8 16 7 6 7 6 7 6 9 15 8 17 8 14 9 8 9 8 9 7 7 3 7 12 7 4 9 14 8 18 9 9 7 2 7 1 7 4 7 11 9 8 8 10 8 13 7 2 9 6 9 11 7 2 7 9
;
data run_survey_n;
  input grade _total_;
datalines;
7 1824
8 1025
9 1151
;
%start(run_survey)
%keep(Statistics Quantiles GeometricMeans)
proc surveymeans data=run_survey total=run_survey_n mean clm geomean quantile=(0.25 0.5 0.75) var std sum;
  stratum grade;
  var spending;
  weight weight;
run;
%done()
%keep(ChiSq LRChiSq WChiSq)
proc surveyfreq data=run_survey total=run_survey_n;
  strata grade;
  tables half*high / chisq lrchisq wchisq;
  weight weight;
run;
%done()
%keep(ChiSq)
proc surveyfreq data=run_survey total=run_survey_n;
  strata grade;
  tables half*high / chisq(secondorder);
  weight weight;
run;
%done(second order)
%show
