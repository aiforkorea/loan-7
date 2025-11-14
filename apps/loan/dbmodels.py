# apps/loan/dbmodels.py

from apps.extensions import db
from sqlalchemy import BigInteger, DECIMAL, PrimaryKeyConstraint, ForeignKeyConstraint, ForeignKey
from sqlalchemy.orm import relationship

# apps/dbmodels.py에서 User, PredictionResult 모델을 참조한다고 가정
from apps.dbmodels import User, PredictionResult 

# --- 1. CustInfo 모델 (고객 기본 정보) ---
class CustInfo(db.Model):
    __tablename__ = 'cust_info'
    # 💡 수정: db.String(8) -> db.Date (날짜 조작 효율성 향상)
    base_dt = db.Column(db.Date, primary_key=True) 
    
    # 💡 수정: String(10) -> Integer, users.username -> users.id 참조
    cust_id = db.Column(db.Integer, ForeignKey('users.id'), primary_key=True)
    
    gender = db.Column(db.String(10), nullable=True)
    married = db.Column(db.String(5), nullable=True)
    education = db.Column(db.String(20), nullable=True)
    self_employed = db.Column(db.String(5), nullable=True)
    
    # 관계: User.id를 참조하므로 primaryjoin 제거하고 단순하게 설정
    user = relationship('User')
    # 내부 관계
    family_members = relationship('FamilyInfo', back_populates='parent_cust', lazy='dynamic')

    def __repr__(self):
        return f"<CustInfo {self.base_dt}/{self.cust_id}>"

# --- 2. FamilyInfo 모델 (가족 정보) ---
class FamilyInfo(db.Model):
    __tablename__ = 'family_info'
    
    # 💡 수정: db.String(8) -> db.Date
    base_dt = db.Column(db.Date, primary_key=True)
    # 💡 수정: cust_id를 Integer로 변경 (CustInfo 참조 타입에 맞춤)
    cust_id = db.Column(db.Integer, primary_key=True)
    family_cust_id = db.Column(db.String(10), primary_key=True)
    
    living_together = db.Column(db.String(5), nullable=True)
    
    # Foreign Key Constraint (CustInfo와의 복합키 참조)
    __table_args__ = (
        ForeignKeyConstraint(
            ['base_dt', 'cust_id'], 
            ['cust_info.base_dt', 'cust_info.cust_id'] # 타입은 자동으로 매칭됨
        ),
        PrimaryKeyConstraint('base_dt', 'cust_id', 'family_cust_id')
    )
    parent_cust = relationship('CustInfo', back_populates='family_members')

    def __repr__(self):
        return f"<FamilyInfo {self.base_dt}/{self.cust_id}/{self.family_cust_id}>"

# --- 3. LoanDefaultAccount 모델 (연체 계좌 정보) ---
class LoanDefaultAccount(db.Model):
    __tablename__ = 'loan_default_account'
    
    loan_account_id = db.Column(db.String(12), primary_key=True)
    
    # 💡 수정: db.String(8) -> db.Date
    registration_date = db.Column(db.Date, nullable=True) 
    registration_time = db.Column(db.String(6), nullable=True)
    loan_default = db.Column(db.String(5), nullable=True)
    
    loan_applicants = relationship('LoanApplicantInfo', back_populates='loan_account', lazy='dynamic')

    def __repr__(self):
        return f"<LoanDefaultAccount {self.loan_account_id}>"

# --- 4. LoanApplicantInfo 모델 (대출 신청 정보) ---
class LoanApplicantInfo(db.Model):
    __tablename__ = 'loan_applicant_info'
    
    applicant_id = db.Column(db.String(10), primary_key=True)
    
    # 💡 수정: db.String(8) -> db.Date
    applicant_date = db.Column(db.Date, nullable=False) 
    applicant_time = db.Column(db.String(6), nullable=False)   # Date이므로 time은 필요없음. 다만, 마이그레이션시 필요
    
    # 💡 수정: String(10) -> Integer, users.username -> users.id 참조
    # User 모델 참조
    cust_id = db.Column(db.Integer, ForeignKey('users.id'), nullable=False)
    
    applicant_income = db.Column(BigInteger, nullable=True)
    coapplicant_income = db.Column(BigInteger, nullable=True)
    credit_history = db.Column(DECIMAL(5, 2), nullable=True)
    property_area = db.Column(db.String(10), nullable=True)
    loan_amount = db.Column(BigInteger, nullable=True)
    loan_amount_term = db.Column(db.Integer, nullable=True)

    # 심사 상태 (새로 추가)
    loan_status = db.Column(db.String(20), default='심사대기', nullable=False) # '심사대기', '심사중', '승인', '거절'

    # FK: LoanDefaultAccount 참조
    loan_account_id = db.Column(db.String(12), ForeignKey('loan_default_account.loan_account_id'), nullable=True)
    
    # 관계: User.id를 참조하므로 primaryjoin 제거하고 단순하게 설정
#    applicant_user = relationship('User')
    applicant_user = relationship('User', backref='loan_applications', lazy=True)
    # 내부 관계
    loan_account = relationship('LoanDefaultAccount', back_populates='loan_applicants')

    def __repr__(self):
        return f"<LoanApplicantInfo {self.applicant_id}>"

# --- 5. LoanResult 모델 (PredictionResult 상속) ---
class LoanResult(PredictionResult):
    """
    PredictionResult 모델을 상속받아 대출 예측 결과를 저장합니다.
    Single Table Inheritance (STI)를 사용하여 부모 테이블 'prediction_results'에 저장됩니다.
    """
    
    # STI의 경우 __tablename__을 명시적으로 선언하지 않음
    # ForeignKey를 사용하여 부모 모델의 Primary Key를 참조합니다.
    
    # 부모 PredictionResult의 PK를 참조하는 Secondary Foreign Key이자 PK
    id = db.Column(db.Integer, ForeignKey('prediction_results.id'), primary_key=True)
    
    # 대출 예측 결과에 특화된 필드 추가
    # 어떤 대출 신청 건에 대한 예측인지 연결
    applicant_id = db.Column(db.String(10), nullable=True, index=True, comment="대출 신청 ID")
    
    # 예측 시 사용된 주요 입력값 (선택 사항: 데이터 무결성 및 추적성 확보)
    loan_amount = db.Column(db.BigInteger, nullable=True, comment="신청 대출 금액")
    applicant_income = db.Column(db.BigInteger, nullable=True, comment="신청인 수입액")

    # STI 설정을 통해 부모 모델에 이 자식 모델의 정체를 등록합니다.
    __mapper_args__ = {
        'polymorphic_identity': 'loan_prediction' # PredictionResult.type 필드에 저장될 값
    }

    def __repr__(self) -> str:
        return (
            f"<LoanResult("
            f"user_id={self.user_id}, "
            f"predicted_class='{self.predicted_class}', "
            f"applicant_id='{self.applicant_id}'"
            f")>"
        )

# apps/loan/dbmodels.py 파일 하단에 추가

# --- 6. Ineligible_Loan_Model_Features_Target 모델 (특징 및 목표 변수) ---
class IneligibleLoanModelFeaturesTarget(db.Model):
    __tablename__ = 'ineligible_loan_model_features_target'
    
    # 복합 기본 키 설정
    __table_args__ = (
        PrimaryKeyConstraint('base_ym', 'applicant_id', name='pk_loan_features_target'),
    )
    
    base_ym = db.Column(db.String(8), nullable=False) # 기준 연월
    applicant_id = db.Column(db.String(10), nullable=False)  # 신청 ID (LoanApplicantInfo FK는 아님)
    gender = db.Column(db.String(10))   # 성별
    married = db.Column(db.String(5))    # 결혼여부
    family_dependents = db.Column(db.String(21))  # 가족구성원수 구분
    education = db.Column(db.String(20))    # 대학졸업 구분
    self_employed = db.Column(db.String(5))   # 자영업여부
    applicant_income = db.Column(db.BigInteger)   # 신청인 수입액
    coapplicant_income = db.Column(db.BigInteger)   # 공동 신청인 수입액
    loan_amount_term = db.Column(db.Integer)   # 대출기간
    credit_history = db.Column(db.Numeric(5, 2))   # 신용기록값
    property_area = db.Column(db.String(10))  # 주거지역
    loan_status = db.Column(db.String(12))   # 대출상태 구분(정답지)

    def __repr__(self):
        return f"<LoanFeaturesTarget {self.base_ym}/{self.applicant_id}>"    
