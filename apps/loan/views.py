# apps/loan/views.py

from decimal import Decimal
from flask import render_template, redirect, url_for, flash, request, abort, current_app
from flask_login import current_user, login_required
from sqlalchemy import func
from sqlalchemy import and_
from datetime import date, datetime
from . import loan
from .forms import CustInfoForm, ExpertSearchForm
from .forms import FamilyInfoForm
from .forms import LoanApplicationForm, ExpertApplicationSearchForm, ExpertDecisionForm
# 1. apps/dbmodels에서 db, User, UserType, MatchStatus를 가져와야 함을 가정
from apps.dbmodels import db, User, UserType # LoanResult는 loan/dbmodels에 정의됨
# 2. Loan 모듈 모델 (apps/loan/dbmodels.py)
from .dbmodels import CustInfo, FamilyInfo, LoanApplicantInfo, LoanResult
from apps.extensions import db as main_db # 앱의 메인 DB 인스턴스
# 추가
from apps.decorators import expert_required, admin_required
from flask_login import login_required

import uuid # applicant_id 생성을 위해 추가

# services.py의 MLService 클래스 로딩
from .services import MLService # 새로 정의된 서비스 임포트
# MLService 인스턴스 초기화 (앱 컨텍스트 내에서 실행되어야 함)
# 실제 애플리케이션 팩토리에서는 앱 컨텍스트에 바인딩하는 것이 좋습니다.
# 여기서는 뷰 함수 내에서 필요할 때마다 인스턴스를 생성합니다. (/apply 에서 확인)


# 커스텀 데코레이터 정의 (apps.decorators 등에서 정의되어야 함을 가정)
# -------------------- 사용자(User) CRUD --------------------

@loan.route('/register', methods=['GET', 'POST'])
@login_required
def user_register():
    """사용자: 대출 신청 전 기본 인적 사항 등록 (Create)"""
    # 1. 이미 등록된 최신 CustInfo 레코드가 있는지 확인
    latest_info = CustInfo.query.filter_by(cust_id=current_user.id) \
                                .order_by(CustInfo.base_dt.desc()) \
                                .first()
    
    if latest_info:
        # 이미 등록된 정보가 있으면 수정/조회 페이지로 리디렉션
        flash('이미 고객 정보가 등록되어 있습니다. 정보를 확인하거나 수정해 주세요.', 'info')
        return redirect(url_for('loan.user_view_update'))
    
    form = CustInfoForm()
    
    if form.validate_on_submit():
        try:
            # 새로운 CustInfo 레코드 생성 (base_dt는 현재 날짜)
            new_info = CustInfo(
                base_dt=date.today(), # 현재 날짜로 기준일 설정
                cust_id=current_user.id,
                gender=form.gender.data,
                married=form.married.data,
                education=form.education.data,
                self_employed=form.self_employed.data
            )
            main_db.session.add(new_info)
            main_db.session.commit()
            
            flash('고객 기본 정보 등록이 완료되었습니다. 이제 대출 신청이 가능합니다.', 'success')
            return redirect(url_for('loan.user_view_update'))
            
        except Exception as e:
            main_db.session.rollback()
            current_app.logger.error(f"CustInfo 등록 오류: {e}")
            flash('정보 등록 중 오류가 발생했습니다.', 'danger')

    return render_template('loan/user_register.html', form=form, title='고객 정보 등록')


@loan.route('/profile', methods=['GET', 'POST'])
@login_required
def user_view_update():
    """사용자: 자신의 최신 정보 확인 및 수정 (Read & Update)"""
    
    # 1. 최신 CustInfo 레코드 조회
    latest_info = CustInfo.query.filter_by(cust_id=current_user.id) \
                                .order_by(CustInfo.base_dt.desc()) \
                                .first()
    
    if not latest_info:
        flash('등록된 고객 정보가 없습니다. 먼저 정보를 등록해 주세요.', 'warning')
        return redirect(url_for('loan.user_register'))
    
    form = CustInfoForm(obj=latest_info)
    
    if form.validate_on_submit():
        # Update (새로운 base_dt로 레코드 생성)
        try:
            # 기존 레코드를 직접 업데이트하는 대신, base_dt를 현재 날짜로 하여 새 레코드를 생성하여 이력 관리
            new_info = CustInfo(
                base_dt=date.today(), # 새 기준일
                cust_id=current_user.id,
                gender=form.gender.data,
                married=form.married.data,
                education=form.education.data,
                self_employed=form.self_employed.data
            )
            main_db.session.add(new_info)
            main_db.session.commit()
            
            flash('고객 정보가 성공적으로 수정되었습니다.', 'success')
            return redirect(url_for('loan.user_view_update'))
            
        except Exception as e:
            main_db.session.rollback()
            current_app.logger.error(f"CustInfo 수정 오류: {e}")
            flash('정보 수정 중 오류가 발생했습니다.', 'danger')

    # GET 요청 시 폼에 최신 데이터 미리 채우기
    elif request.method == 'GET':
        # form = CustInfoForm(obj=latest_info) # 이미 위에서 obj=latest_info로 초기화됨

        # 사용자 정보 (User 모델)의 is_deleted 상태 확인
        is_deleted = current_user.is_deleted

    return render_template('loan/user_view_update.html', 
                           form=form, 
                           latest_info=latest_info, 
                           title='고객 정보 확인/수정',
                           is_deleted=current_user.is_deleted)


@loan.route('/delete', methods=['POST'])
@login_required
def user_soft_delete():
    """사용자: User 모델의 is_deleted 플래그를 True로 설정 (Soft Delete)"""
    # CustInfo가 아닌 User 모델의 is_deleted를 관리
    if not current_user.is_authenticated:
        abort(403) # 권한 없음

    try:
        # User 모델의 soft_delete 메서드 사용 가정
        current_user.soft_delete() # is_deleted=True, is_active=False
        main_db.session.commit()
        
        # 로그아웃 처리 (필수)
        # flask_login의 logout_user 함수가 필요함
        # from flask_login import logout_user
        # logout_user()
        
        flash('회원 탈퇴(Soft Delete)가 성공적으로 처리되었습니다.', 'success')
        # 로그아웃 후 홈 또는 로그인 페이지로 리디렉션
        return redirect(url_for('auth.login')) 
        
    except Exception as e:
        main_db.session.rollback()
        current_app.logger.error(f"User Soft Delete 오류: {e}")
        flash('회원 탈퇴 처리 중 오류가 발생했습니다.', 'danger')
        return redirect(url_for('loan.user_view_update'))


# -------------------- 전문가(Expert) CRUD (Read) --------------------

@loan.route('/expert/list', methods=['GET'])
@expert_required
def expert_list():
    """전문가: 고객 목록 검색 및 페이지네이션 (Read)"""
    form = ExpertSearchForm(request.args)
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    # User와 CustInfo를 Join하고, CustInfo의 최신 base_dt를 기준으로 Distinct한 User를 가져와야 함.
    # 단순화를 위해, 여기서는 is_deleted=False인 User 목록을 기준으로 검색합니다.
    query = User.query.filter_by(is_deleted=False)
    
    search_type = form.search_type.data if form.search_type.data else 'username'
    search_query = form.search_query.data
    
    if search_query:
        if search_type == 'username':
            query = query.filter(User.username.ilike(f'%{search_query}%'))
        elif search_type == 'email':
            query = query.filter(User.email.ilike(f'%{search_query}%'))
        elif search_type == 'cust_id' and search_query.isdigit():
            query = query.filter(User.id == int(search_query))
        else:
            flash('검색어가 유효하지 않습니다.', 'warning')
            
    # 정렬 및 페이지네이션
    pagination = query.order_by(User.id.asc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # 템플릿에 전달할 인자 준비 (페이지네이션 매크로를 위해 필요)
    filtered_args = {k: v for k, v in request.args.items() if k != 'page'}

    return render_template('loan/expert_list.html', 
                           form=form, 
                           pagination=pagination, 
                           filtered_args=filtered_args,
                           title='고객 목록 검색')


# -------------------- 전문가(Expert) CRUD (Read) (family_info 고려 수정) --------------------

@loan.route('/expert/detail/<int:cust_id>', methods=['GET'])
@expert_required
def expert_detail(cust_id):
    """전문가: 특정 고객의 상세 정보 및 최신 CustInfo, FamilyInfo 조회 (Read)"""
    
    # 1. User 정보 조회
    user = User.query.get_or_404(cust_id)
    
    # 2. 해당 고객의 최신 CustInfo 레코드 조회
    latest_info = CustInfo.query.filter_by(cust_id=user.id) \
                                .order_by(CustInfo.base_dt.desc()) \
                                .first()
    
    # 3. 모든 CustInfo 이력 조회 (기존 로직 유지)
    all_history = CustInfo.query.filter_by(cust_id=user.id) \
                                .order_by(CustInfo.base_dt.desc()) \
                                .all()
    
    # 4. 최신 CustInfo를 기준으로 FamilyInfo 조회 (FamilyInfo 추가)
    family_members = []
    if latest_info:
        family_members = FamilyInfo.query.filter(
            and_(
                FamilyInfo.cust_id == user.id,
                FamilyInfo.base_dt == latest_info.base_dt
            )
        ).all()
    
    if user.is_deleted:
        flash('이 고객은 탈퇴(Soft Delete) 처리된 계정입니다.', 'danger')

    return render_template('loan/expert_detail.html', 
                           user=user, 
                           latest_info=latest_info, 
                           all_history=all_history,
                           family_members=family_members, # FamilyInfo 추가
                           title=f'{user.username} 고객 상세 정보')

# family_info
@loan.route('/family', methods=['GET', 'POST'])
@login_required
def user_family_manage():
    """사용자: 가족 구성원 정보 관리 (Create, Read)"""
    
    # 1. 최신 CustInfo 레코드 조회 (FamilyInfo는 CustInfo에 종속)
    latest_cust_info = CustInfo.query.filter_by(cust_id=current_user.id) \
                                     .order_by(CustInfo.base_dt.desc()) \
                                     .first()
                                     
    if not latest_cust_info:
        flash('먼저 고객 기본 정보(CustInfo)를 등록해야 가족 정보를 관리할 수 있습니다.', 'warning')
        return redirect(url_for('loan.user_register'))

    # 2. FamilyInfo 조회
    family_members = FamilyInfo.query.filter(
        and_(
            FamilyInfo.cust_id == current_user.id,
            FamilyInfo.base_dt == latest_cust_info.base_dt # CustInfo의 최신 base_dt와 일치하는 가족 정보만 조회
        )
    ).all()
    
    form = FamilyInfoForm()
    
    if form.validate_on_submit():
        try:
            # 중복 체크: 복합키 (base_dt, cust_id, family_cust_id)
            existing = FamilyInfo.query.get((latest_cust_info.base_dt, current_user.id, form.family_cust_id.data))
            
            if existing:
                # Update (수정)
                existing.living_together = form.living_together.data
                main_db.session.add(existing)
                flash(f"가족 구성원 '{form.family_cust_id.data}' 정보가 수정되었습니다.", 'success')
            else:
                # Create (등록)
                new_family = FamilyInfo(
                    base_dt=latest_cust_info.base_dt, # 최신 CustInfo의 base_dt를 사용
                    cust_id=current_user.id,
                    family_cust_id=form.family_cust_id.data,
                    living_together=form.living_together.data
                )
                main_db.session.add(new_family)
                flash(f"가족 구성원 '{form.family_cust_id.data}' 정보가 등록되었습니다.", 'success')
                
            main_db.session.commit()
            return redirect(url_for('loan.user_family_manage'))
            
        except Exception as e:
            main_db.session.rollback()
            current_app.logger.error(f"FamilyInfo CRUD 오류: {e}")
            flash('가족 정보 처리 중 오류가 발생했습니다.', 'danger')

    return render_template('loan/user_family_manage.html', 
                           form=form, 
                           family_members=family_members, 
                           latest_cust_info=latest_cust_info,
                           title='가족 정보 관리')


@loan.route('/family/delete/<family_id>', methods=['POST'])
@login_required
def user_family_delete(family_id):
    """사용자: 특정 가족 구성원 항목 삭제 (Delete - 물리적 삭제)"""
    
    latest_cust_info = CustInfo.query.filter_by(cust_id=current_user.id) \
                                     .order_by(CustInfo.base_dt.desc()) \
                                     .first()
                                     
    if not latest_cust_info:
        flash('고객 정보가 없어 삭제 권한을 확인할 수 없습니다.', 'danger')
        return redirect(url_for('loan.user_family_manage'))

    try:
        # 삭제 대상 레코드 조회 (복합키 사용)
        family_member = FamilyInfo.query.get_or_404(
            (latest_cust_info.base_dt, current_user.id, family_id)
        )
        
        main_db.session.delete(family_member)
        main_db.session.commit()
        
        flash(f"가족 구성원 '{family_id}' 정보가 성공적으로 삭제되었습니다.", 'success')
        
    except Exception as e:
        main_db.session.rollback()
        current_app.logger.error(f"FamilyInfo 삭제 오류: {e}")
        flash('가족 정보 삭제 중 오류가 발생했습니다.', 'danger')
        
    return redirect(url_for('loan.user_family_manage'))

# -------------------- 사용자(User) LoanApplicantInfo CRUD --------------------
# 일부 수정
@loan.route('/apply', methods=['GET', 'POST'])
@login_required
def user_apply():
    """사용자: 대출 신청 (Create)"""
    
    # CustInfo 등록 여부 확인 (신청 필수 조건)
    latest_cust_info = CustInfo.query.filter_by(cust_id=current_user.id) \
                                     .order_by(CustInfo.base_dt.desc()) \
                                     .first()
                                     
    if not latest_cust_info:
        flash('대출 신청 전에 먼저 고객 기본 정보를 등록해 주세요.', 'warning')
        return redirect(url_for('loan.user_register'))
        
    form = LoanApplicationForm()
    
    if form.validate_on_submit():
        try:
            # 1. 대출 신청 레코드 생성(CREATE)
            # 신청 ID 생성 (간단한 UUID 기반)
            new_applicant_id = 'AP-' + str(uuid.uuid4()).split('-')[0].upper()
            
            # 신용 기록 (Credit History)은 여기서는 임의로 1.00으로 가정하거나,
            # 별도 API를 통해 조회해야 함. 여기서는 더미 값 사용.
            dummy_credit_history = Decimal('1.00') 
            
            # 현재 시각을 'HHMMSS' 형식 등의 문자열로 포맷
            current_time_str = datetime.now().strftime("%H%M%S")
            new_application = LoanApplicantInfo(
                applicant_id=new_applicant_id,
                applicant_date=date.today(),
                applicant_time=current_time_str,  # <--- 유효한 시간 값 설정
                cust_id=current_user.id,
                applicant_income=form.applicant_income.data,
                coapplicant_income=form.coapplicant_income.data,
                loan_amount=form.loan_amount.data,
                loan_amount_term=form.loan_amount_term.data,
                property_area=form.property_area.data,
                credit_history=dummy_credit_history, # 더미 값 사용
                loan_status='심사대기'
            )
            main_db.session.add(new_application)
            main_db.session.flush()   # ID 확보를 위한 임시 커밋

            # ---
            # 2. ML 예측 실행 및 결과 저장( ML 추가한 내용 )
            ml_service = MLService()
            ml_service.run_prediction_and_save(new_application)
            # 최종 커밋
            main_db.session.commit()
            # ---

            flash('대출 신청이 성공적으로 접수되었습니다. 예측 심사 완료', 'success')  # 일부 워드 수정
            return redirect(url_for('loan.user_applications'))
            
        except Exception as e:
            main_db.session.rollback()
            current_app.logger.error(f"대출 신청 오류: {e}")
            flash('대출 신청 중 오류가 발생했습니다.', 'danger')

    return render_template('loan/user_apply.html', form=form, title='대출 신청')


@loan.route('/applications', methods=['GET'])
@login_required
def user_applications():
    """사용자: 자신의 신청 내역 조회 (Read)"""
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    # 자신의 신청 내역만 조회
    query = LoanApplicantInfo.query.filter_by(cust_id=current_user.id)
    
    pagination = query.order_by(LoanApplicantInfo.applicant_date.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    filtered_args = {k: v for k, v in request.args.items() if k != 'page'}

    return render_template('loan/user_applications.html', 
                           pagination=pagination, 
                           filtered_args=filtered_args,
                           title='나의 대출 신청 내역')


# -------------------- 전문가(Expert) LoanApplicantInfo CRUD (Read/Update) --------------------

@loan.route('/expert/applications', methods=['GET'])
@expert_required
def expert_applications():
    """전문가: 심사 대상 신청서 목록 조회 (Read)"""
    form = ExpertApplicationSearchForm(request.args)
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    query = LoanApplicantInfo.query.join(User, User.id == LoanApplicantInfo.cust_id)
    
    search_type = form.search_type.data
    search_query = form.search_query.data
    status_filter = form.status_filter.data
    
    # 1. 검색어 필터링
    if search_query:
        if search_type == 'applicant_id':
            query = query.filter(LoanApplicantInfo.applicant_id.ilike(f'%{search_query}%'))
        elif search_type == 'cust_id' and search_query.isdigit():
            query = query.filter(LoanApplicantInfo.cust_id == int(search_query))
    
    # 2. 상태 필터링
    if status_filter:
        query = query.filter(LoanApplicantInfo.loan_status == status_filter)
            
    # 정렬 및 페이지네이션
    pagination = query.order_by(LoanApplicantInfo.applicant_date.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    filtered_args = {k: v for k, v in request.args.items() if k != 'page'}

    return render_template('loan/expert_applications.html', 
                           form=form, 
                           pagination=pagination, 
                           filtered_args=filtered_args,
                           title='심사 대상 신청서 목록')

# -- 전문가용 ML 수정
@loan.route('/expert/decision/<string:applicant_id>', methods=['GET', 'POST'])
@expert_required
def expert_decision(applicant_id):
    """전문가: 심사 및 상태 변경 (Read & Update) - 예측 결과가 없으면 재실행"""
    
    # 1. 신청서 조회
    application = LoanApplicantInfo.query.filter_by(applicant_id=applicant_id).first_or_404()
    
    # 2. 연체 예측 결과 조회
    # LoanResult 모델에서 PredictionResult 부모 필드(predicted_class)를 조회
    prediction = LoanResult.query.filter_by(applicant_id=applicant_id).first()
    
    # -- 추가본
    # 3. 위에서 prediction이 없으면 즉 예측 결과가 없으면, 강제로 ML 재실행

    if not prediction:
        flash('예측 결과가 없어 모델을 재실행합니다.', 'info')
        try:
            ml_service = MLService()
            prediction = ml_service.run_prediction_and_save(application)
        except Exception as e:
            current_app.logger.error(f"예측 재실행 오류: {e}")
            flash('예측 시스템 재실행 중 치명적인 오류가 발생했습니다.', 'danger')
            prediction = None

    # 4. 폼 초기화
    form = ExpertDecisionForm(loan_status=application.loan_status)
    
    if form.validate_on_submit():
        # Update 로직
        try:
            application.loan_status = form.loan_status.data
            # 전문가 코멘트 저장을 위한 필드가 LoanApplicantInfo에 없으므로,
            # 별도 Log 테이블이나 LoanApplicantInfo에 필드 추가 필요.
            # 여기서는 상태만 변경한다고 가정.
            main_db.session.commit()
            
            flash(f"신청서 ID {applicant_id}의 심사 상태가 '{application.loan_status}'(으)로 변경되었습니다.", 'success')
            return redirect(url_for('loan.expert_applications'))
            
        except Exception as e:
            main_db.session.rollback()
            current_app.logger.error(f"심사 결정 오류: {e}")
            flash('심사 결정 중 오류가 발생했습니다.', 'danger')

    return render_template('loan/expert_decision.html', 
                           application=application, 
                           prediction=prediction,
                           form=form,
                           title=f'심사 결정: {applicant_id}')


