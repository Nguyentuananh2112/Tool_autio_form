import { fireEvent, render, screen } from '@testing-library/react';

import { WeightSliderRow } from './WeightSliderRow';

describe('dòng thanh kéo tỷ lệ', () => {
  it('cột thanh kéo luôn có bề rộng tối thiểu, không được co về 0 (BUG-022)', () => {
    render(<WeightSliderRow label="Nam" value={50} onChange={() => {}} />);
    const columns = screen.getByTestId('weight-row').className;
    expect(columns).not.toContain('minmax(0,1fr)');
    // cả bố cục hẹp lẫn rộng đều giữ thanh kéo ≥ 8rem
    expect(columns.match(/minmax\(8rem,1fr\)/g)).toHaveLength(2);
  });

  it('kéo thanh và gõ số đều cập nhật tỷ lệ, gõ quá 100 bị chặn', () => {
    const onChange = vi.fn();
    render(<WeightSliderRow label="Nữ" value={50} onChange={onChange} />);
    fireEvent.change(screen.getByRole('slider', { name: 'Nữ' }), { target: { value: '70' } });
    fireEvent.change(screen.getByRole('spinbutton', { name: 'Tỷ lệ % cho Nữ' }), { target: { value: '150' } });
    expect(onChange.mock.calls).toEqual([[70], [100]]);
  });
});
