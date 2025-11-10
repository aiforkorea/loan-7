# apps/loan/forms.py

from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, Optional

# 공통 유효성 검사 옵션
GENDER_CHOICES = [('', '선택'), ('Male', '남성'), ('Female', '여성')]
MARRIED_CHOICES = [('', '선택'), ('Yes', '기혼'), ('No', '미혼')]
EDUCATION_CHOICES = [('', '선택'), ('Graduate', '대학 졸업'), ('Not Graduate', '대학 미졸업')]
EMPLOYED_CHOICES = [('', '선택'), ('Yes', '자영업'), ('No', '비자영업')]


class CustInfoForm(FlaskForm):
    """사용자 정보 등록 및 수정 폼"""
    gender = SelectField(
        '성별',
        choices=GENDER_CHOICES,
        validators=[DataRequired(message='성별은 필수 항목입니다.')]
    )
    married = SelectField(
        '결혼 여부',
        choices=MARRIED_CHOICES,
        validators=[DataRequired(message='결혼 여부는 필수 항목입니다.')]
    )
    education = SelectField(
        '교육 수준',
        choices=EDUCATION_CHOICES,
        validators=[DataRequired(message='교육 수준은 필수 항목입니다.')]
    )
    self_employed = SelectField(
        '자영업 여부',
        choices=EMPLOYED_CHOICES,
        validators=[DataRequired(message='자영업 여부는 필수 항목입니다.')]
    )
    submit = SubmitField('정보 저장')


class ExpertSearchForm(FlaskForm):
    """전문가 고객 정보 검색 폼"""
    search_type = SelectField(
        '검색 기준',
        choices=[
            ('username', '사용자 이름'), 
            ('email', '이메일'), 
            ('cust_id', '고객 ID')
        ],
        validators=[DataRequired()]
    )
    search_query = StringField(
        '검색어',
        validators=[Optional(), Length(max=100)]
    )
    search_submit = SubmitField('검색')

# FamilyInfo 전용 선택지
LIVING_TOGETHER_CHOICES = [('', '선택'), ('Yes', '동거'), ('No', '비동거')]

class FamilyInfoForm(FlaskForm):
    """가족 구성원 정보 등록 및 수정 폼"""
    # FamilyInfo의 cust_id와 base_dt는 뷰에서 처리하므로 폼에 포함하지 않음
    
    # family_cust_id는 사용자가 임의로 지정하기보다, 시스템이 GUID 등을 사용하는 것이 좋으나,
    # 여기서는 사용자가 임의의 ID를 입력한다고 가정합니다 (Unique해야 함).
    # 복합키의 일부이므로, 수정 시에는 HiddenField로 전달하고 등록 시에만 입력받는 구조가 좋으나,
    # 여기서는 단순화를 위해 등록/수정에 모두 사용합니다.
    family_cust_id = StringField(
        '가족 구성원 식별자 (예: F-001)',
        validators=[
            DataRequired(message='식별자는 필수 항목입니다.'), 
            Length(min=1, max=10)
        ]
    )
    
    living_together = SelectField(
        '동거 여부',
        choices=LIVING_TOGETHER_CHOICES,
        validators=[DataRequired(message='동거 여부는 필수 항목입니다.')]
    )
    
    submit = SubmitField('정보 저장/수정')
