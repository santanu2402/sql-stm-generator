CREATE OR REPLACE PROCEDURE update_employee_salary(
    p_department_id INT,
    p_performance_year INT,
    p_increment_percent DECIMAL(5,2)
)
RETURNS TABLE (
    updated_count INT,
    total_increment DECIMAL(15,2),
    avg_new_salary DECIMAL(12,2)
)
AS $$
DECLARE
    v_employee RECORD;
    v_updated_count INT := 0;
    v_total_increment DECIMAL(15,2) := 0;
    v_avg_salary DECIMAL(12,2) := 0;
    v_new_salary DECIMAL(12,2);
    v_increment_amount DECIMAL(12,2);
    v_performance_rating VARCHAR(10);
BEGIN
    -- Process employees in the specified department
    FOR v_employee IN
        SELECT 
            e.employee_id,
            e.employee_name,
            e.current_salary,
            e.hire_date,
            pr.rating,
            pr.score
        FROM employees e
        INNER JOIN performance_reviews pr 
            ON e.employee_id = pr.employee_id
        WHERE e.department_id = p_department_id
            AND pr.review_year = p_performance_year
            AND e.status = 'ACTIVE'
            AND pr.score >= 60
    LOOP
        BEGIN
            -- Determine performance rating category
            v_performance_rating := CASE
                WHEN v_employee.score >= 90 THEN 'EXCELLENT'
                WHEN v_employee.score >= 75 THEN 'GOOD'
                ELSE 'AVERAGE'
            END;
            
            -- Calculate increment based on performance
            v_increment_amount := CASE
                WHEN v_performance_rating = 'EXCELLENT' THEN v_employee.current_salary * (p_increment_percent * 1.5) / 100
                WHEN v_performance_rating = 'GOOD' THEN v_employee.current_salary * p_increment_percent / 100
                ELSE v_employee.current_salary * (p_increment_percent * 0.5) / 100
            END;
            
            v_new_salary := v_employee.current_salary + v_increment_amount;
            
            -- Update employee salary
            UPDATE employees 
            SET 
                current_salary = v_new_salary,
                last_increment_date = CURRENT_DATE,
                last_increment_amount = v_increment_amount,
                updated_at = NOW()
            WHERE employee_id = v_employee.employee_id;
            
            -- Log the salary change
            INSERT INTO salary_history (
                employee_id,
                old_salary,
                new_salary,
                increment_amount,
                performance_rating,
                change_date,
                changed_by
            ) VALUES (
                v_employee.employee_id,
                v_employee.current_salary,
                v_new_salary,
                v_increment_amount,
                v_performance_rating,
                CURRENT_DATE,
                CURRENT_USER
            );
            
            -- Track totals
            v_updated_count := v_updated_count + 1;
            v_total_increment := v_total_increment + v_increment_amount;
            
        EXCEPTION WHEN OTHERS THEN
            -- Log errors
            INSERT INTO error_audit (
                table_name,
                record_id,
                error_message,
                error_timestamp
            ) VALUES (
                'employees',
                v_employee.employee_id,
                SQLERRM,
                NOW()
            );
        END;
    END LOOP;
    
    -- Calculate average new salary
    SELECT AVG(current_salary) INTO v_avg_salary
    FROM employees
    WHERE department_id = p_department_id
        AND status = 'ACTIVE';
    
    -- Return summary
    RETURN QUERY SELECT v_updated_count, v_total_increment, v_avg_salary;
END;
$$;
