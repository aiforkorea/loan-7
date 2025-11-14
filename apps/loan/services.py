# apps/loan/services.py (신규 파일)

import pickle
import numpy as np
from datetime import datetime
from decimal import Decimal
from sqlalchemy import func
from flask import current_app
from apps.dbmodels import db as main_db # 메인 DB 인스턴스
from .dbmodels import CustInfo, FamilyInfo, LoanApplicantInfo, LoanResult

# --- 가상 ML 모델 정의 ---
class DummyLoanModel:
    """
    실제 ML 모델(예: Scikit-learn Logistic Regression)을 대체하는 더미 클래스입니다.
    실제 배포 시에는 joblib 등으로 저장된 모델 파일을 로드해야 합니다.
    """
    MODEL_VERSION = "v1.0.0"
    
    def __init__(self):
        # 실제 모델 로딩: self.model = joblib.load('path/to/loan_model.pkl')
        pass 

    def predict(self, features: np.ndarray) -> str:
        """
        주어진 특징 배열을 바탕으로 예측 클래스를 반환합니다.
        Y: 승인 가능성 높음 (연체 가능성 낮음), N: 연체 가능성 높음
        """
        # features는 (1, N) 형태의 2차원 배열로 들어옵니다.
        # 단일 샘플(첫 번째 행)만 추출합니다.
        
        # features.shape가 (1, N)이므로, features[0]이 1차원 샘플 데이터가 됩니다.
        # 만약 features의 크기가 0이라면 예외 처리가 필요하지만, 여기서는 단일 신청 건이므로
        # features.shape[0]이 1이라고 가정하고 features[0]을 사용합니다.
        
        if features.shape[0] == 0:
            return 'N' # 데이터가 없으면 거절 처리
            
        # --- 수정된 부분: 단일 샘플 추출 ---
        sample = features[0]
        
        # sample[0]: applicant_income, sample[1]: loan_amount, sample[2]: credit_history
        
        # sample의 크기가 3 미만인 경우 (전처리 오류) 안전 장치
        if len(sample) < 3:
            current_app.logger.error("ML 모델 입력 특징 개수 부족 오류")
            return 'N'

        income = sample[0]
        loan_amount = sample[1]
        credit_history = sample[2]
        # -----------------------------------

        # 더미 예측 로직: Income과 Loan Amount에 따라 임의의 결과 반환
        if credit_history >= 1.00 and income > 40000000 and loan_amount < 200000000:
            return 'Y' # 승인
        elif credit_history < 1.00 or loan_amount > 500000000:
            return 'N' # 거절/연체 위험
        else:
            # 50% 확률로 랜덤 예측
            return 'Y' if np.random.rand() < 0.5 else 'N'

class MLService:
    """
    ML 모델 예측을 위한 데이터 준비, 실행 및 결과 저장을 담당하는 서비스 클래스
    """
    def __init__(self):
        self.model = DummyLoanModel()
        self.model_version = self.model.MODEL_VERSION

    def _prepare_features(self, application: LoanApplicantInfo) -> np.ndarray:
        """
        LoanApplicantInfo 및 관련 CustInfo, FamilyInfo를 
        ML 모델 입력 형식(수치형 배열)으로 변환합니다.
        """
        
        # 1. CustInfo (최신 정보 조회)
        latest_cust = CustInfo.query.filter_by(cust_id=application.cust_id) \
                                 .order_by(CustInfo.base_dt.desc()).first()
        
        # 2. FamilyInfo (최신 base_dt 기준 부양가족 수 계산)
        # latest_cust가 None일 수 있으므로 안전하게 처리
        family_count = 0
        if latest_cust:
            family_count = FamilyInfo.query.filter_by(cust_id=application.cust_id, base_dt=latest_cust.base_dt).count()
        
        # 3. 특징 배열 구성 (예시: 수입, 대출액, 신용, 부양가족수 등)
        gender_map = {'Male': 1, 'Female': 0}
        married_map = {'Yes': 1, 'No': 0}
        education_map = {'Graduate': 1, 'Not Graduate': 0}
        employed_map = {'Yes': 1, 'No': 0}
        area_map = {'Urban': 2, 'Semiurban': 1, 'Rural': 0}

        features = [
            float(application.applicant_income), # Decimal to float 변환
            float(application.loan_amount),       # Decimal to float 변환
            float(application.credit_history), # DECIMAL to float
            
            # CustInfo 특징 (정보가 없으면 0으로 대체)
            gender_map.get(latest_cust.gender, 0) if latest_cust else 0,
            married_map.get(latest_cust.married, 0) if latest_cust else 0,
            education_map.get(latest_cust.education, 0) if latest_cust else 0,
            employed_map.get(latest_cust.self_employed, 0) if latest_cust else 0,
            
            # LoanApplicantInfo의 문자열 필드를 누락하여 추가
            area_map.get(application.property_area, 0), # <--- 누락된 필드 추가

            # FamilyInfo 특징
            family_count
        ]
        
        # 모델은 (샘플 수, 특징 수) 형태의 2D 배열을 기대하므로 reshape
        return np.array([features])

    def run_prediction_and_save(self, application: LoanApplicantInfo) -> LoanResult:
        """
        예측을 실행하고 결과를 LoanResult 모델에 저장합니다.
        """
        # 1. 특징 데이터 준비
        features_array = self._prepare_features(application)
        
        # 2. 예측 실행
        # predicted_class = self.model.predict(features_array)[0] # 기존 코드
        predicted_class = self.model.predict(features_array)     # DummyModel이 이미 'Y' 또는 'N'을 반환하므로 [0]을 제거
        
        # 3. 예측 결과를 LoanResult에 저장
        try:
            LoanResult.query.filter_by(applicant_id=application.applicant_id).delete()
            main_db.session.commit()
            
            new_result = LoanResult(
                user_id=application.cust_id,
                service_id='loan_service',
                predicted_class=predicted_class,
                model_version=self.model_version,
                created_at=datetime.utcnow(),
                applicant_id=application.applicant_id
            )
            
            main_db.session.add(new_result)
            main_db.session.commit()
            
            return new_result
            
        except Exception as e:
            main_db.session.rollback()
            current_app.logger.error(f"ML 예측 결과 저장 오류: {e}")
            raise e